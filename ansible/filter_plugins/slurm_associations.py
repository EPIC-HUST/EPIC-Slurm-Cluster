"""Small, testable helpers for the Slurm association Ansible role."""

from __future__ import annotations

from collections import Counter


def _association_key(association: dict) -> tuple[str, str, str]:
    # Slurm identifies a user permission by Account, User, and Partition. Keep
    # the partition in the key so a host-specific Association cannot be
    # accidentally treated as a cluster-wide permission.
    return (
        association["account"],
        association["user"],
        association["partition"],
    )


def _normalize_fairshare(value: str | int) -> int | str:
    text = str(value).strip()
    return int(text) if text.isdigit() else text


def _tres_names(value: str) -> set[str]:
    return {
        assignment.split("=", maxsplit=1)[0]
        for assignment in value.split(",")
        if "=" in assignment
    }


def _tres_update(desired: str, current: str) -> str:
    """Set desired TRES values and explicitly clear undeclared old values."""

    # sacctmgr does not remove an old TRES when a new value is written. Emit an
    # explicit -1 for stale names so the declared state really converges.
    desired_names = _tres_names(desired)
    stale_names = sorted(_tres_names(current) - desired_names)
    assignments = [assignment for assignment in desired.split(",") if assignment]
    assignments.extend(f"{name}=-1" for name in stale_names)
    return ",".join(assignments)


def slurm_partition_argument(partition: str) -> str:
    """Build an unambiguous sacctmgr partition selector."""

    return f"Partition={partition}" if partition else 'Partition=""'


def _parse_association_rows(rows: list[str], cluster_name: str) -> list[dict]:
    associations = []

    for row in rows:
        # sacctmgr preserves hierarchy indentation in Account even with
        # --parsable2, so normalize field edges before comparing names.
        columns = [column.strip() for column in row.split("|")]
        if len(columns) < 6 or columns[0] != cluster_name:
            continue

        associations.append(
            {
                "account": columns[1],
                "user": columns[2],
                "partition": columns[3],
                "fairshare": _normalize_fairshare(columns[4]),
                "group_tres": columns[5],
                "qos": columns[6] if len(columns) >= 7 else "",
                "default_qos": columns[7] if len(columns) >= 8 else "",
            }
        )

    return associations


def build_desired_state(
    users: list[dict],
    accounts: list[dict],
    partitions: list[dict],
    default_qos: str = "",
    project_qos_users: list[str] | None = None,
) -> dict:
    """Build the complete declared account and partition-association state."""

    # Account Associations describe organization-level shares and limits;
    # user Associations below describe the partitions a person may use. They
    # are intentionally represented separately even though both live in
    # SlurmDBD.
    account_names = {account["name"] for account in accounts}
    member_counts = Counter(user["slurm_account"] for user in users if not user["disabled"])
    users_by_name = {user["name"]: user for user in users}
    associations = []
    authorization_matrix = {}
    project_qos_users = set(project_qos_users or [])

    desired_accounts = []
    for account in accounts:
        desired_accounts.append(
            {
                "name": account["name"],
                "description": account["description"],
                "organization": account.get("organization", account["name"]),
                "fairshare": member_counts[account["name"]],
                "group_tres": account.get("group_tres", ""),
            }
        )
        associations.append(
            {
                "account": account["name"],
                "user": "",
                "partition": "",
                "fairshare": member_counts[account["name"]],
                "group_tres": account.get("group_tres", ""),
            }
        )

    for partition in partitions:
        authorized_users = sorted(
            user["name"] for user in users
            if not user["disabled"] and "slurm" in user["access"].get(partition["host"], [])
        )
        authorization_matrix[partition["name"]] = authorized_users

        for user_name in authorized_users:
            user = users_by_name[user_name]
            allowed_qos = [default_qos] if default_qos else []
            if user_name in project_qos_users:
                allowed_qos.append("project")
            associations.append(
                {
                    "account": user["slurm_account"],
                    "user": user_name,
                    "partition": partition["name"],
                    "fairshare": 1,
                    "group_tres": "",
                    "qos": ",".join(allowed_qos),
                    "default_qos": default_qos,
                }
            )

    associations.sort(key=_association_key)

    submitters = {row["user"] for row in associations if row["user"]}
    return {
        "accounts": desired_accounts,
        "users": [
            {"name": user["name"], "default_account": user["slurm_account"]}
            for user in users if user["name"] in submitters
        ],
        "associations": associations,
        "authorization_matrix": authorization_matrix,
        "managed_accounts": sorted(account_names),
        "managed_users": sorted(users_by_name),
        "expired_users": [u["name"] for u in users if u.get("expired")],
        "managed_partitions": sorted(authorization_matrix),
    }


def plan_association_changes(
    desired_state: dict, current_rows: list[str], cluster_name: str
) -> dict:
    """Compare declared partition Associations with SlurmDBD state."""

    # Only user Associations are planned here. Cluster-level Account
    # Associations are handled by plan_account_changes so their fair-share and
    # GrpTRES values cannot be confused with partition permissions.
    desired = {
        _association_key(association): association
        for association in desired_state["associations"]
        if association["user"]
    }
    # Expired users keep their existing, submission-blocked associations so
    # running jobs can finish. A renewal reconciles their grants before thaw.
    expired = set(desired_state.get("expired_users", []))
    managed_users = set(desired_state["managed_users"])
    managed_partitions = set(desired_state["managed_partitions"])
    current = {}

    for association in _parse_association_rows(current_rows, cluster_name):
        # Slurm owns the root hierarchy; this role only manages lab identities.
        if association["account"] == "root" or association["user"] == "root":
            continue

        if association["user"] in expired:
            continue
        is_managed_user = association["user"] in managed_users
        is_managed_partition = association["partition"] in managed_partitions
        if is_managed_user or (association["user"] and is_managed_partition):
            current[_association_key(association)] = association

    additions = [desired[key] for key in sorted(desired.keys() - current.keys())]
    updates = []
    for key in sorted(desired.keys() & current.keys()):
        if (
            desired[key]["fairshare"] != current[key]["fairshare"]
            or desired[key]["group_tres"] != current[key]["group_tres"]
            or desired[key].get("qos", "") != current[key].get("qos", "")
            or desired[key].get("default_qos", "")
            != current[key].get("default_qos", "")
        ):
            update = desired[key].copy()
            update["group_tres_update"] = _tres_update(
                desired[key]["group_tres"], current[key]["group_tres"]
            )
            updates.append(update)
    keep = [
        desired[key]
        for key in sorted(desired.keys() & current.keys())
        if desired[key]["fairshare"] == current[key]["fairshare"]
        and desired[key]["group_tres"] == current[key]["group_tres"]
        and desired[key].get("qos", "") == current[key].get("qos", "")
        and desired[key].get("default_qos", "")
        == current[key].get("default_qos", "")
    ]

    # Account Associations are managed by plan_account_changes. This planner
    # owns only user Associations, including stale global user Associations.
    removals = [
        current[key]
        for key in sorted(current.keys() - desired.keys())
        if current[key]["user"]
    ]

    return {
        "add_associations": additions,
        "update_associations": updates,
        "remove_associations": removals,
        "keep_associations": keep,
    }


def plan_account_changes(
    desired_state: dict,
    current_account_rows: list[str],
    current_association_rows: list[str],
    cluster_name: str,
) -> dict:
    """Plan Account entities and their cluster-level Associations."""

    current_accounts = {}
    for row in current_account_rows:
        columns = [column.strip() for column in row.split("|")]
        if len(columns) >= 3:
            current_accounts[columns[0]] = {
                "description": columns[1],
                "organization": columns[2],
            }

    current_cluster_associations = {
        association["account"]: association
        for association in _parse_association_rows(
            current_association_rows,
            cluster_name,
        )
        if not association["user"] and not association["partition"]
    }

    add_accounts = []
    update_accounts = []
    add_cluster_associations = []
    update_cluster_associations = []

    for account in desired_state["accounts"]:
        account_name = account["name"]

        if account_name not in current_accounts:
            # Adding an Account with Cluster= also creates this Association.
            add_accounts.append(account)
            continue

        current_account = current_accounts[account_name]
        current_metadata = (
            current_account["description"].casefold(),
            current_account["organization"].casefold(),
        )
        desired_metadata = (
            account["description"].casefold(),
            account["organization"].casefold(),
        )
        if current_metadata != desired_metadata:
            update_accounts.append(account)

        desired_association = {
            "account": account_name,
            "fairshare": account["fairshare"],
            "group_tres": account["group_tres"],
        }
        current_association = current_cluster_associations.get(account_name)

        if current_association is None:
            add_cluster_associations.append(desired_association)
        elif (
            current_association["fairshare"] != account["fairshare"]
            or current_association["group_tres"] != account["group_tres"]
        ):
            update = desired_association.copy()
            update["group_tres_update"] = _tres_update(
                account["group_tres"],
                current_association["group_tres"],
            )
            update_cluster_associations.append(update)

    return {
        "add_accounts": add_accounts,
        "update_accounts": update_accounts,
        "add_cluster_associations": add_cluster_associations,
        "update_cluster_associations": update_cluster_associations,
    }


def plan_user_default_changes(desired_state: dict, current_rows: list[str]) -> list[dict]:
    """Return users missing from SlurmDBD or carrying a wrong default Account."""

    current = {}
    for row in current_rows:
        columns = row.split("|")
        if len(columns) >= 2:
            current[columns[0]] = columns[1]

    return [
        user
        for user in desired_state["users"]
        if current.get(user["name"]) != user["default_account"]
    ]


def find_jobs_blocking_removals(removals: list[dict], job_rows: list[str]) -> list[dict]:
    """Match running or pending jobs to associations scheduled for removal."""

    # Removing an Association can invalidate queued/running work. Report the
    # exact blockers so an administrator can decide what to do before any
    # destructive sacctmgr operation is attempted.
    blockers = []
    for row in job_rows:
        columns = row.split("|")
        if len(columns) < 5:
            continue

        user, account, partition, job_id, state = columns[:5]
        for association in removals:
            user_matches = not association["user"] or association["user"] == user
            partition_matches = (
                not association["partition"]
                or association["partition"] == partition
            )
            if (
                user_matches
                and association["account"] == account
                and partition_matches
                and state in {"PENDING", "RUNNING"}
            ):
                blockers.append(
                    {
                        "job_id": job_id,
                        "state": state,
                        "user": user,
                        "account": account,
                        "partition": partition,
                    }
                )

    return blockers


class FilterModule:
    """Expose helpers as ordinary Ansible filters."""

    def filters(self) -> dict:
        return {
            "slurm_desired_state": build_desired_state,
            "slurm_association_plan": plan_association_changes,
            "slurm_account_plan": plan_account_changes,
            "slurm_user_default_plan": plan_user_default_changes,
            "slurm_blocking_jobs": find_jobs_blocking_removals,
            "slurm_partition_argument": slurm_partition_argument,
        }
