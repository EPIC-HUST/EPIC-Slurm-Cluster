#!/usr/bin/python3 -I
"""Manage the EPIC controller's user registry and deploy one consistent revision."""

import argparse
import copy
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

import yaml


ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"
REGISTRY = Path("/srv/epic/registry")
RIGHTS = ("ssh", "slurm")


def today():
    """Use the same calendar day for scheduled and interactive changes."""
    return dt.datetime.now(ZoneInfo("Asia/Shanghai")).date()


def parse_date(value):
    """Accept only canonical ISO calendar dates."""
    require(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value),
            "expected YYYY-MM-DD")
    return dt.date.fromisoformat(value)


def status(user, day):
    """Classify a user without modifying the manual suspension flag."""
    if user["disabled"]:
        return "disabled"
    if not user.get("expires_at"):
        return "permanent"
    left = (parse_date(user["expires_at"]) - day).days
    if left <= 0:
        return "expired"
    return "expiring" if left <= 30 else "active"


def set_validity(user, args, day):
    """Renew from the later of today and the current exclusive cutoff."""
    if args.expires is not None:
        cutoff = parse_date(args.expires)
    elif args.days is not None:
        require(args.days > 0, "duration must be positive")
        start = max(day, parse_date(user["expires_at"])) if user.get("expires_at") else day
        cutoff = start + dt.timedelta(days=args.days)
    else:
        user["expires_at"] = None
        return
    require(cutoff > day, "expiry must be after today")
    user["expires_at"] = cutoff.isoformat()


def read_yaml(path):
    """Load trusted infrastructure definitions."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_json(path, data):
    """Replace a complete file on the same filesystem."""
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except Exception:
            temp.unlink(missing_ok=True)
            raise
    os.replace(temp, path)


def require(condition, message):
    """Reject an invalid operation before persistence or deployment."""
    if not condition:
        raise ValueError(message)


def by_name(entries):
    """Index a manifest without silently discarding duplicate names."""
    index = {row["name"]: row for row in entries}
    require(len(index) == len(entries), "duplicate name")
    return index


def migrate(legacy, policy):
    """Expand the old account allowlists and explicit exceptions exactly once."""
    data = read_yaml(legacy / "users.yml")
    parts = read_yaml(legacy / "slurm_partitions.yml")["slurm_partitions"]
    require(parts and len({p["host"] for p in parts}) == len(parts),
            "legacy partitions must use distinct hosts")
    require({part["host"]: part["name"] for part in parts} == policy.partitions,
            "legacy and current partition inventories differ")
    for user in data["cluster_users"]:
        access = {host: ["ssh"] for host in user.pop("ssh_access")}
        for part in parts:
            allowed = (user["slurm_account"] in part["allowed_accounts"]
                       or user["name"] in part["allowed_users"])
            if allowed and user["name"] not in part["denied_users"]:
                access.setdefault(part["host"], []).append("slurm")
        user.update(access=access, disabled=False, created_at=None, expires_at=None)
    data.update(schema=1, revision=1)
    return data


class Policy:
    """Validate identities against the controller's infrastructure definitions."""

    def __init__(self, ansible):
        """Read the controller, known hosts, accounts and protected operators."""
        variables = ansible / "vars"
        inventory = read_yaml(ansible / "inventory/hosts.yml")["all"]["children"]
        self.controller, = inventory["controllers"]["hosts"]
        self.compute = {host for group in inventory["compute_nodes"]["children"]
                        for host in inventory[group]["hosts"]}
        parts = read_yaml(variables / "slurm_partitions.yml")["slurm_partitions"]
        self.partitions = {p["host"]: p["name"] for p in parts}
        require(len(parts) == len(self.partitions) == len(by_name(parts))
                and self.compute == set(self.partitions), "expected one partition per compute host")
        self.accounts = by_name(read_yaml(variables / "slurm_accounts.yml")["slurm_accounts"])
        admins = read_yaml(variables / "administrators.yml")
        self.superadmins = set(admins["epic_superadministrators"]) | {"root", "administrator"}
        self.protected = set(admins["epic_superadministrators"] + admins["epic_operators"])

    def validate(self, data):
        """Keep the deployment input restricted to known, typed user fields."""
        require(data["schema"] == 1 and type(data["revision"]) is int, "unknown registry schema")
        groups = by_name(data["access_groups"])
        users = by_name(data["cluster_users"])
        require(users and groups and self.protected <= users.keys(), "missing users, groups or admins")
        require(len({g["gid"] for g in groups.values()}) == len(groups), "duplicate group GID")
        for name, group in groups.items():
            require(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,31}", name)
                    and 20000 <= group["gid"] < 30000, f"invalid group {name}")
        used = set()
        for name, user in users.items():
            # Pre-expiry snapshots have no reliable creation date.
            user.setdefault("created_at", None)
            user.setdefault("expires_at", None)
            require(set(user) == {"name", "uid", "gid", "home", "shell", "groups", "created_at",
                                   "expires_at", "slurm_account", "access", "disabled"},
                    f"{name}: invalid fields")
            if user["created_at"] is not None:
                parse_date(user["created_at"])
            if user["expires_at"] is not None:
                parse_date(user["expires_at"])
                require(name not in self.protected, "administrators must have permanent access")
            require(re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name)
                    and name not in groups and name not in {"root", "administrator"},
                    f"invalid username {name}")
            uid = user["uid"]
            require(type(uid) is int and 10000 <= uid < 20000 and uid == user["gid"]
                    and uid not in used, f"{name}: invalid or duplicate UID/GID {uid}")
            used.add(uid)
            require(user["home"] == f"/home/{name}" and user["shell"] in ("/bin/bash", "/bin/sh"),
                    f"{name}: unexpected home or shell")
            require(type(user["disabled"]) is bool and not (user["disabled"] and name in self.protected),
                    f"{name}: invalid disabled flag")
            require(isinstance(user["groups"], list) and set(user["groups"]) <= groups.keys()
                    and len(set(user["groups"])) == len(user["groups"]), f"{name}: invalid groups")
            require(user["slurm_account"] in self.accounts, f"{name}: unknown Slurm account")
            require(isinstance(user["access"], dict), f"{name}: expected access mapping")
            for host, rights in user["access"].items():
                require(host in self.compute and isinstance(rights, list) and rights
                        and set(rights) <= set(RIGHTS) and len(set(rights)) == len(rights),
                        f"{name}: invalid access for {host}")


def hosts_for(user, right):
    """Return effective compute hosts for a single capability."""
    if not user or user["disabled"]:
        return set()
    return {host for host, rights in user["access"].items() if right in rights}


def plan(policy, current, applied, full=False, defer=(), retry=None, automatic=False):
    """Select per-host work while keeping the entire registry for global decisions."""
    expired = set(current.get("expired_users", []))
    frozen = set((applied or {}).get("expired_users", []))
    # A partial freeze needs reconciliation whether the user is still expired
    # or was renewed before the retry.
    interrupted = set((retry or {}).get("freeze", []))
    frozen.update(interrupted)
    previous = by_name(applied["cluster_users"]) if applied else {}
    users = by_name(current["cluster_users"])
    require(previous.keys() <= users.keys(), "missing identity: use disable instead of deletion")
    require(set(defer) <= policy.compute, "only compute nodes may be deferred")
    full = full or not applied or current["access_groups"] != applied["access_groups"]
    controller = policy.controller
    hosts = policy.compute | {controller}
    tasks = {task: {host: set() for host in sorted(hosts)}
             for task in ("identity", "ssh", "quota")}
    slurm_users = set()
    for name, user in users.items():
        old = previous.get(name)
        if old:
            require(old["uid"] == user["uid"], f"{name}: UID changes require manual intervention")
        lifecycle = (full or not old or name in interrupted or user["disabled"] != old["disabled"]
                     or (name in expired) != (name in frozen))
        if (lifecycle or user["groups"] != old["groups"] or user["shell"] != old["shell"]
                or user["expires_at"] != old["expires_at"]):
            for host in hosts:
                tasks["identity"][host].add(name)
        if full or not old:
            for host in hosts:
                tasks["quota"][host].add(name)
        ssh_hosts = hosts_for(user, "ssh") ^ hosts_for(old, "ssh")
        if full or (old and lifecycle):
            ssh_hosts = hosts
        if lifecycle or ssh_hosts:
            for host in ssh_hosts | {controller}:
                tasks["ssh"][host].add(name)
        if lifecycle or user["slurm_account"] != old["slurm_account"] or (
                hosts_for(user, "slurm") != hosts_for(old, "slurm")):
            slurm_users.add(name)

    # A failed run may have changed some hosts. Reconcile those targets even
    # when an operator subsequently reverts the original edit.
    deferred = (applied or {}).get("pending", {})
    for pending in ({} if automatic else deferred, retry or {}, (retry or {}).get("pending", {})):
        slurm_users.update(pending.get("slurm_users", []))
        full |= pending.get("full", False)
        for task, targets in tasks.items():
            for host, names in pending.get(task, {}).items():
                targets[host].update(names)
    for host in hosts - set(defer) - {controller}:
        tasks["ssh"][controller].update(tasks["ssh"][host])
    if automatic:
        # Do not retry unrelated pending edits or touch deferred machines.
        defer = set(defer) | {host for targets in deferred.values() for host in targets}
    # Only clear a Linux deadline previously managed by this tool.
    clear_dates = {n for n, old in previous.items() if old["expires_at"] and not users[n]["expires_at"]}
    clear_dates.update((retry or {}).get("clear_dates", []))
    clear_dates.update((applied or {}).get("clear_dates", []))
    result = {"slurm": bool(slurm_users), "slurm_users": sorted(slurm_users),
              "clear_dates": sorted(clear_dates),
              "automatic": automatic, "freeze": sorted(expired & slurm_users),
              "thaw": sorted(frozen - expired - {n for n, u in users.items() if u["disabled"]}),
              "full": full, "pending": {}}
    for task, targets in tasks.items():
        result[task] = {h: sorted(names) for h, names in targets.items() if names and h not in defer}
        result["pending"][task] = {h: sorted(names) for h, names in targets.items() if names and h in defer}
    if automatic:
        for task, targets in deferred.items():
            for host, names in targets.items():
                result["pending"][task][host] = sorted(set(names) | set(result["pending"][task].get(host, [])))
    return result


def edit(args, data, policy, day):
    """Change one record. Each access argument replaces one host's grants."""
    users = by_name(data["cluster_users"])
    name = args.name
    require(name not in policy.protected or os.environ.get("SUDO_USER", "root")
            in policy.superadmins, "administrator identities are protected")
    if args.command == "add":
        require(name not in users, f"{name} already exists")
        user = dict(name=name, uid=args.uid, gid=args.uid, home=f"/home/{name}",
                    shell="/bin/bash", disabled=False, groups=[], access={}, created_at=day.isoformat())
        set_validity(user, args, day)
        data["cluster_users"].append(user)
    else:
        require(name in users, f"unknown user {name}")
        user = users[name]
        if args.command == "renew":
            set_validity(user, args, day)
            return
        require(not user["disabled"] or args.command in ("disable", "enable"),
                "enable the user before editing grants")
    if args.command in ("disable", "enable"):
        user["disabled"] = args.command == "disable"
        return
    if args.account is not None:
        user["slurm_account"] = args.account
    if args.groups is not None:
        user["groups"] = args.groups.split(",") if args.groups else []
    for value in args.access:
        host, _, rights = value.partition("=")
        require(host in policy.compute, f"unknown host {host}")
        if rights == "none":
            user["access"].pop(host, None)
        else:
            user["access"][host] = sorted(rights.split(","))


def audit(root, command, **fields):
    """Record who requested a change and what was changed."""
    event = dict(time=dt.datetime.now(dt.timezone.utc).isoformat(),
                 actor=os.environ.get("SUDO_USER", "root"), action=command, **fields)
    with (root / "history.jsonl").open("a") as stream:
        print(json.dumps(event), file=stream)


def verify_local_user(user):
    """Check the live controller identity even during administrator transitions."""
    import grp
    import pwd

    entry = pwd.getpwnam(user["name"])
    require((entry.pw_uid, entry.pw_gid) == (user["uid"], user["gid"])
            and entry.pw_shell == user["shell"], "controller identity is not active or does not match")
    groups = {grp.getgrgid(gid).gr_name for gid in os.getgrouplist(entry.pw_name, entry.pw_gid)}
    privileged = {"epic-operators", "epic-superadmins", "sudo", "wheel", "docker", "lxd"}
    require(groups.isdisjoint(privileged), "privileged controller account")


def ood_password(root, policy, users, name, day):
    """Let htpasswd prompt directly. Never accept password text in CLI arguments."""
    require(name not in policy.protected and name in users, "expected an ordinary registered user")
    applied = json.loads((root / "applied.json").read_text())
    policy.validate(applied)
    deployed = by_name(applied["cluster_users"]).get(name)
    require(deployed and deployed["uid"] == users[name]["uid"], "deploy this identity first")
    for user in (deployed, users[name]):
        require(status(user, day) not in ("disabled", "expired"), "account is disabled or expired")
    require(name not in applied.get("expired_users", []), "deploy the renewal first")
    for filename in ("inflight.json", "expiry-inflight.json"):
        pending = root / filename
        if pending.exists():
            work = json.loads(pending.read_text())
            require(name not in work["ssh"].get(policy.controller, []),
                    "finish the interrupted deployment first")
    verify_local_user(deployed)
    require(sys.stdin.isatty(), "use an interactive terminal for OOD passwords")
    try:
        subprocess.run(["/usr/bin/htpasswd", "-B", "-C", "10", "/etc/ood/auth/htpasswd", name],
                       check=True, env={"LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"})
    except (OSError, subprocess.CalledProcessError):
        audit(root, "ood-passwd-failed", user=name)
        raise
    audit(root, "ood-passwd", user=name)


def deploy(root, ansible, data, work, check):
    """Run only the selected stages and commit a baseline after success."""
    if not any(work[k] for k in ("slurm", "identity", "ssh", "quota")):
        print("No runnable changes.")
        return
    retry = root / ("expiry-inflight.json" if work["automatic"] else "inflight.json")
    if not check:
        write_json(retry, work)
    with tempfile.TemporaryDirectory(dir=root) as directory:
        request = Path(directory) / "request.json"
        write_json(request, {"epic_registry": data, "epic_plan": work})
        cmd = ["/usr/bin/ansible-playbook", "playbooks/user_onboarding.yml",
               "--extra-vars", "@" + str(request)]
        if check:
            cmd.append("--check")
        env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root",
               "LANG": "C.UTF-8", "ANSIBLE_CONFIG": str(ansible / "ansible.cfg")}
        try:
            subprocess.run(cmd, cwd=ansible, env=env, check=True)
        except (OSError, subprocess.CalledProcessError):
            audit(root, "check-failed" if check else "apply-failed", revision=data["revision"])
            raise
    if not check:
        (root / "snapshots").mkdir(exist_ok=True)
        suffix = "-expiry-" + today().isoformat() if work["automatic"] else ""
        write_json(root / "snapshots" / f"{data['revision']}{suffix}.json", data)
        delayed = {name for names in work["pending"]["identity"].values() for name in names}
        write_json(root / "applied.json", dict(data, pending=work["pending"],
                                               clear_dates=sorted(delayed.intersection(work["clear_dates"]))))
        retry.unlink()
        if not work["automatic"]:
            (root / "expiry-inflight.json").unlink(missing_ok=True)
        audit(root, "expire" if work["automatic"] else "apply", revision=data["revision"],
              pending=work["pending"], freeze=work["freeze"], thaw=work["thaw"])


def changes(data, applied):
    """Summarize human-visible edits separately from deferred and retry work."""
    old = by_name(applied["cluster_users"]) if applied else {}
    result = {}
    for user in data["cluster_users"]:
        name = user["name"]
        if name not in old:
            result[name] = {"add": user}
        elif old[name] != user:
            result[name] = {
                field: {"before": old[name][field], "after": value}
                for field, value in user.items() if old[name][field] != value
            }
    return result


def parser():
    """Describe controller commands without exposing arbitrary Ansible arguments."""
    cli = argparse.ArgumentParser(prog="epic-user", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="import pre-migration vars once")
    init.add_argument("legacy_dir", type=Path)
    init.add_argument("--adopt", action="store_true", help="use verified import as deployment baseline")
    listing = commands.add_parser("list")
    listing.add_argument("--group")
    listing.add_argument("--account")
    listing.add_argument("--host")
    listing.add_argument("--right", choices=RIGHTS)
    dates = listing.add_mutually_exclusive_group()
    dates.add_argument("--expired", action="store_true")
    dates.add_argument("--expiring", type=int, metavar="DAYS")
    expire = commands.add_parser("expire", help="enforce only previously deployed expiration dates")
    expire.add_argument("--check", action="store_true")
    expire.add_argument("--defer", action="append", default=[], metavar="COMPUTE_HOST")
    commands.add_parser("history").add_argument("--last", type=int, default=20)
    commands.add_parser("validate")
    commands.add_parser("ood-passwd", help="interactively set an active ordinary user's OOD password").add_argument("name")
    for action in ("show", "add", "edit", "enable", "disable", "renew"):
        sub = commands.add_parser(action)
        sub.add_argument("name")
        if action in ("add", "renew"):
            validity = sub.add_mutually_exclusive_group(required=action == "renew")
            validity.add_argument("--expires", metavar="YYYY-MM-DD")
            validity.add_argument("--valid-days" if action == "add" else "--days", dest="days", type=int)
            validity.add_argument("--permanent", action="store_true")
        if action == "add":
            sub.add_argument("--uid", type=int, required=True)
        if action in ("edit", "add"):
            sub.add_argument("--account", required=action == "add")
            sub.add_argument("--groups", help="comma-separated complete Linux group list")
            sub.add_argument("--access", action="append", default=[], metavar="HOST=ssh,slurm|none")
    for action in ("plan", "check", "apply"):
        sub = commands.add_parser(action)
        sub.add_argument("--full", action="store_true")
        sub.add_argument("--defer", action="append", default=[], metavar="COMPUTE_HOST")
        if action == "apply":
            sub.add_argument("--revision", type=int, help="require the reviewed registry revision")
    return cli


def run(args, root, ansible):
    """Serialize reads, edits and deployments with a single controller lock."""
    import fcntl

    policy = Policy(ansible)
    current = root / "registry.json"
    baseline = root / "applied.json"
    retry = root / "inflight.json"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        action = args.command
        if action == "init":
            require(os.environ.get("SUDO_USER", "root") in ("administrator", "root"),
                    "bootstrap administrator only")
            require(not current.exists() and not baseline.exists(), "registry already initialized")
            data = migrate(args.legacy_dir, policy)
            policy.validate(data)
            write_json(current, data)
            if args.adopt:
                write_json(baseline, data)
                (root / "snapshots").mkdir(exist_ok=True)
                write_json(root / "snapshots/1.json", data)
            audit(root, action, adopted=args.adopt)
            print(f"Imported {len(data['cluster_users'])} users")
            return

        day = today()
        automatic = action == "expire"
        if automatic and not baseline.exists():
            print("No deployed registry.")
            return
        data = json.loads((baseline if automatic else current).read_text())
        policy.validate(data)
        users = by_name(data["cluster_users"])
        if action == "list":
            require(args.expiring is None or args.expiring > 0, "expected positive days")
            print("UID    USER                 ACCOUNT       GROUPS              STATUS      EXPIRES     ACCESS")
            for u in sorted(users.values(), key=lambda u: u["uid"]):
                state = status(u, day)
                if args.expired and state != "expired":
                    continue
                if args.expiring is not None and (
                        state not in ("active", "expiring")
                        or (parse_date(u["expires_at"]) - day).days > args.expiring):
                    continue
                if args.group and args.group not in u["groups"]:
                    continue
                if args.account and args.account != u["slurm_account"]:
                    continue
                inactive = state in ("disabled", "expired")
                hosts = hosts_for(u, args.right) if args.right else set(u["access"])
                if inactive:
                    hosts = set()
                if (args.host and args.host not in hosts) or (args.right and not hosts):
                    continue
                access = "-" if inactive else " ".join(
                    h.removeprefix("epic-cluster-compute-") + "=" + ",".join(u["access"][h])
                    for h in sorted(u["access"]))
                print(f"{u['uid']:<7}{u['name']:<21}{u['slurm_account']:<14}"
                      f"{','.join(u['groups']):<20}{state:<12}{u['expires_at'] or '-':<12}{access}")
        elif action == "show":
            user = users[args.name]
            print(json.dumps(dict(user, status=status(user, day)), indent=2))
        elif action == "ood-passwd":
            ood_password(root, policy, users, args.name, day)
        elif action == "history":
            print("\n".join((root / "history.jsonl").read_text().splitlines()[-args.last:]))
        elif action == "validate":
            print(f"OK: {len(users)} users, revision {data['revision']}")
        elif action in ("plan", "check", "apply", "expire"):
            if action == "apply" and args.revision is not None:
                require(args.revision == data["revision"], "revision changed; review plan again")
            applied = json.loads(baseline.read_text()) if baseline.exists() else None
            if applied:
                policy.validate(applied)
            data.pop("pending", None)
            data["expired_users"] = sorted(n for n, u in users.items() if status(u, day) == "expired")
            expiry_retry = root / "expiry-inflight.json"
            if automatic:
                # A clock correction must never silently revive a frozen user.
                data["expired_users"] = sorted(set(data["expired_users"]) |
                                               set(applied.get("expired_users", [])))
                if not expiry_retry.exists() and data["expired_users"] == applied.get("expired_users", []):
                    print("No newly expired accounts.")
                    return
                # A failed manual run may have already replaced some credentials.
                # Never redeploy it from a timer.
                retry = expiry_retry
            prior = json.loads(retry.read_text()) if retry.exists() else {}
            if not automatic and expiry_retry.exists():
                prior["freeze"] = sorted(set(prior.get("freeze", [])) |
                                         set(json.loads(expiry_retry.read_text())["freeze"]))
            work = plan(policy, data, applied, getattr(args, "full", False), args.defer,
                        prior, automatic)
            print(json.dumps(dict(revision=data["revision"], changes=changes(data, applied),
                                  **work), indent=2), flush=True)
            if action != "plan":
                deploy(root, ansible, data, work, action == "check" or (automatic and args.check))
        else:
            before = copy.deepcopy(users.get(args.name))
            edit(args, data, policy, day)
            policy.validate(data)
            after = by_name(data["cluster_users"])[args.name]
            if before == after:
                print("Unchanged")
                return
            data["revision"] += 1
            write_json(current, data)
            audit(root, action, revision=data["revision"], before=before, after=after)
            print(f"Saved revision {data['revision']}. Run epic-user plan before apply.")


if __name__ == "__main__":
    os.umask(0o077)
    args = parser().parse_args()
    try:
        require(os.geteuid() == 0, "run via sudo on the controller")
        run(args, REGISTRY, ANSIBLE)
    except (ValueError, KeyError, OSError, OverflowError, yaml.YAMLError, subprocess.CalledProcessError) as error:
        sys.exit(f"epic-user: {error}")
