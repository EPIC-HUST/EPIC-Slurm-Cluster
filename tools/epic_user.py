#!/usr/bin/python3 -I
"""Manage the EPIC controller's user registry and deploy one consistent revision."""

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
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


def reader_acl(*paths, check=False):
    """Replace access ACLs, including the mask, without granting the owning group access."""
    for path in paths:
        require(not path.is_symlink() and (path.is_dir() or path.is_file()),
                f"unexpected registry path: {path}")
        require(path.stat().st_uid == os.geteuid(), f"unexpected registry owner: {path}")
    for directory, owner, readers in [(True, "rwx", "r-x"), (False, "rw-", "r--")]:
        targets = [str(p) for p in paths if p.is_dir() == directory]
        acl = (f"u::{owner},g::---,g:epic-operators:{readers},"
               f"g:epic-superadmins:{readers},m::{readers},o::---")
        for start in range(0, len(targets), 128):
            cmd = ["/usr/bin/setfacl"]
            if check:
                cmd.append("--test")
            subprocess.run([*cmd, "--set", acl, "--", *targets[start:start + 128]],
                           check=True, stdout=subprocess.DEVNULL)


def yaml_text(data):
    """Keep ISO dates as strings and preserve the order of the registry fields."""
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, explicit_start=True)


def write_yaml(path, data, *, private=False):
    """Apply ACLs to a new inode before atomically publishing it."""
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(yaml_text(data))
            stream.flush()
            if not private:
                reader_acl(temp)
            os.fsync(stream.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def snapshot_dir(root):
    """Create a browsable archive even under the service's restrictive umask."""
    directory = root / "snapshots"
    directory.mkdir(mode=0o700, exist_ok=True)
    reader_acl(directory)
    return directory


STATE_FILES = ("registry", "applied", "inflight", "expiry-inflight", "web-deploy")


def registry_paths(root, extension):
    """Only include known state, never unrelated files or temporary requests."""
    files = [root / f"{name}.{extension}" for name in STATE_FILES]
    return [path for path in files if path.exists()] + sorted(
        (root / "snapshots").glob(f"*.{extension}"))


def convert_registry(root, policy, check):
    """Preflight the entire conversion, resume identical partial copies and archive originals."""
    backup = root.with_name(root.name + "-json-backup")
    sources = registry_paths(root, "json")
    require((root / "registry.json").exists() or (root / "registry.yml").exists(),
            "no initialized registry to migrate")
    require(not (root / "snapshots").is_symlink() and not backup.is_symlink(),
            "unexpected symlink in registry layout")
    for source in sources:
        require(source.is_file() and not source.is_symlink(), f"unexpected file: {source}")
        target = source.with_suffix(".yml")
        archived = backup / source.relative_to(root)
        require(not archived.exists() and not archived.is_symlink(), f"backup exists: {archived}")
        value = json.loads(source.read_text(encoding="utf-8"))
        require(isinstance(value, dict), f"invalid JSON object: {source}")
        if source.stem in ("registry", "applied"):
            policy.validate(copy.deepcopy(value))
        require(yaml.safe_load(yaml_text(value)) == value, f"cannot round-trip {source}")
        require(not target.is_symlink() and (not target.exists() or read_yaml(target) == value),
                f"conflicting YAML already exists: {target}")
    existing = registry_paths(root, "yml")
    for path in existing:
        if path.stem in ("registry", "applied"):
            policy.validate(read_yaml(path))
    history = root / "history.jsonl"
    readers = [root, *existing]
    if history.exists():
        readers.append(history)
    if (root / "snapshots").exists():
        readers.append(root / "snapshots")
    reader_acl(*readers, check=True)
    if check:
        print(f"Would convert {len(sources)} JSON files and refresh administrator read access.")
        return
    snapshot_dir(root)
    if sources:
        backup.mkdir(mode=0o700, exist_ok=True)
        require(backup.stat().st_uid == os.geteuid(), f"unexpected backup owner: {backup}")
        backup.chmod(0o700)
        old_snapshots = backup / "snapshots"
        require(not old_snapshots.is_symlink(), "invalid backup directory")
        old_snapshots.mkdir(mode=0o700, exist_ok=True)
        # Do not retire any JSON before all YAML copies have been verified.
        for source in sources:
            target = source.with_suffix(".yml")
            value = json.loads(source.read_text(encoding="utf-8"))
            if not target.exists():
                write_yaml(target, value)
            require(read_yaml(target) == value, f"verification failed: {target}")
    files = registry_paths(root, "yml")
    reader_acl(*files, *([history] if history.exists() else []))
    for source in sources:
        source.rename(backup / source.relative_to(root))
    reader_acl(root)
    if sources:
        audit(root, "migrate", files=len(sources), backup=str(backup))
        print(f"Archived {len(sources)} JSON files under {backup}")
    print("YAML registry ready. Administrator read access refreshed.")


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

    def role(self, name):
        """Resolve the configured role, giving superadministrators precedence."""
        if name in self.superadmins:
            return "epic-superadmins"
        if name in self.protected:
            return "epic-operators"
        return "user"

    def can_modify(self, actor, name, action):
        """Limit changes to administrator records to resource edits by a superadmin."""
        if name in ("root", "administrator"):
            return False
        return name not in self.protected or (action == "edit" and actor in self.superadmins)

    def validate(self, data):
        """Keep the deployment input restricted to known, typed user fields."""
        require(data["schema"] == 1 and type(data["revision"]) is int, "unknown registry schema")
        groups = by_name(data["access_groups"])
        require(groups.keys().isdisjoint({"epic-operators", "epic-superadmins"}),
                "administrator groups belong in administrators.yml")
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


def deferred_hosts(*records):
    """Older registries recorded only the tasks waiting on each offline host."""
    hosts = set()
    for record in records:
        if record:
            hosts.update(record.get("deferred_hosts", []))
            # A failed resume must not clear a hold recorded only in inflight.yml.
            hosts.update(record.get("resume_hosts", []))
            for targets in record.get("pending", {}).values():
                hosts.update(host for host, names in targets.items() if names)
    return hosts


def plan(policy, current, applied, full=False, defer=(), retry=None, automatic=False, resume=()):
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
    held = deferred_hosts(applied, retry)
    require((set(defer) | held | set(resume)) <= policy.compute, "only compute nodes may be deferred")
    require(not set(defer).intersection(resume), "cannot defer and resume the same host")
    require(set(resume) <= held, "host not deferred; refresh the plan")
    defer = (held | set(defer)) - set(resume)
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
    # A compute-only retry needs an existing public key, never controller
    # authorization, key generation, client configuration or OOD updates.
    key_reads = {name for host in policy.compute - defer for name in tasks["ssh"][host]
                 if name not in tasks["ssh"][controller] and name not in expired
                 and host in hosts_for(users[name], "ssh")}
    # Only clear a Linux deadline previously managed by this tool.
    clear_dates = {n for n, old in previous.items() if old["expires_at"] and not users[n]["expires_at"]}
    clear_dates.update((retry or {}).get("clear_dates", []))
    clear_dates.update((applied or {}).get("clear_dates", []))
    result = {"slurm": bool(slurm_users), "slurm_users": sorted(slurm_users),
              "deferred_hosts": sorted(defer), "resume_hosts": sorted(set(resume)),
              "deferral_changed": defer != deferred_hosts(applied),
              "ssh_key_source_users": sorted(key_reads),
              "ood_remote_users": sorted(tasks["ssh"][controller]),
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
    require(policy.can_modify(os.environ.get("SUDO_USER", "root"), name, args.command),
            "administrator identities are protected")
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
    history = root / "history.jsonl"
    with history.open("a", encoding="utf-8") as stream:
        reader_acl(history)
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
    applied = read_yaml(root / "applied.yml")
    policy.validate(applied)
    deployed = by_name(applied["cluster_users"]).get(name)
    require(deployed and deployed["uid"] == users[name]["uid"], "deploy this identity first")
    for user in (deployed, users[name]):
        require(status(user, day) not in ("disabled", "expired"), "account is disabled or expired")
    require(name not in applied.get("expired_users", []), "deploy the renewal first")
    for filename in ("inflight.yml", "expiry-inflight.yml"):
        pending = root / filename
        if pending.exists():
            work = read_yaml(pending)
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


def has_tasks(work):
    return any(work[k] for k in ("slurm", "identity", "ssh", "quota"))


def deploy(root, ansible, data, work, check):
    """Run only the selected stages and commit a baseline after success."""
    if not has_tasks(work):
        if work["deferral_changed"]:
            # Persist an operator decision even with an otherwise idle cluster.
            # Never advance the deployed revision or discard interrupted work.
            if not check:
                baseline = root / "applied.yml"
                write_yaml(baseline, dict(read_yaml(baseline), deferred_hosts=work["deferred_hosts"]))
                audit(root, "defer", deferred_hosts=work["deferred_hosts"])
            return
        print("No runnable changes.")
        return
    retry = root / ("expiry-inflight.yml" if work["automatic"] else "inflight.yml")
    if not check:
        write_yaml(retry, work)
    with tempfile.TemporaryDirectory(dir=root) as directory:
        request = Path(directory) / "request.yml"
        write_yaml(request, {"epic_registry": data, "epic_plan": work}, private=True)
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
        snapshot_dir(root)
        suffix = "-expiry-" + today().isoformat() if work["automatic"] else ""
        write_yaml(root / "snapshots" / f"{data['revision']}{suffix}.yml", data)
        delayed = {name for names in work["pending"]["identity"].values() for name in names}
        write_yaml(root / "applied.yml", dict(data, pending=work["pending"], deferred_hosts=work["deferred_hosts"],
                                               clear_dates=sorted(delayed.intersection(work["clear_dates"]))))
        retry.unlink()
        if not work["automatic"]:
            (root / "expiry-inflight.yml").unlink(missing_ok=True)
        audit(root, "expire" if work["automatic"] else "apply", revision=data["revision"],
              pending=work["pending"], deferred_hosts=work["deferred_hosts"],
              freeze=work["freeze"], thaw=work["thaw"])


def prepare_deployment(root, policy, data, applied, day, args):
    """Resolve expiry and retry scopes identically for interactive and web requests."""
    automatic = args.command == "expire"
    users = by_name(data["cluster_users"])
    retry = root / "inflight.yml"
    data.pop("pending", None)
    data["expired_users"] = sorted(n for n, u in users.items() if status(u, day) == "expired")
    expiry_retry = root / "expiry-inflight.yml"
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
    prior = read_yaml(retry) if retry.exists() else {}
    # Respect offline hosts across manual and expiry runs without importing
    # unapproved manual changes into the expiry timer.
    other = root / "inflight.yml" if automatic else expiry_retry
    if other.exists():
        other_work = read_yaml(other)
        prior["deferred_hosts"] = sorted(deferred_hosts(prior, other_work))
        if not automatic:
            prior["freeze"] = sorted(set(prior.get("freeze", [])) | set(other_work["freeze"]))
    return plan(policy, data, applied, getattr(args, "full", False), args.defer,
                prior, automatic, getattr(args, "resume", ()))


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


def web_job(root):
    """Report only the last job. A crashed transient service cannot leave a permanent lock."""
    path = root / "web-deploy.yml"
    if not path.exists():
        return {}
    job = read_yaml(path)
    if job["status"] == "running":
        unit = "epic-user-web-" + job["id"] + ".service"
        try:
            result = subprocess.run(["/usr/bin/systemctl", "show", "--property=ActiveState",
                                     "--value", unit], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            # Keep the directory browsable and refuse another job until status is known.
            return job
        if result.stdout.strip() in ("failed", "inactive") or result.returncode == 4:
            job = read_yaml(path)
            if job["status"] == "running" and unit == "epic-user-web-" + job["id"] + ".service":
                job["status"] = "interrupted"
    return job


def web_scope(args, root, policy):
    """Bind approval to both registry versions, retry work and deferred hosts."""
    data = read_yaml(root / "registry.yml")
    applied = read_yaml(root / "applied.yml") if (root / "applied.yml").exists() else None
    require(data["revision"] == args.revision, "revision changed")
    policy.validate(data)
    if applied:
        policy.validate(applied)
    work = prepare_deployment(root, policy, data, applied, today(), args)
    require(not work["full"], "full deployment requires the terminal")
    digest = json.dumps([data, applied, work, sorted(args.defer)], sort_keys=True).encode()
    plan_id = hashlib.sha256(digest).hexdigest()
    return data, work, plan_id


def web_deploy(args, root, ansible, policy):
    """Queue only incremental checks and applies. The caller holds the registry lock."""
    actor = os.environ.get("SUDO_USER")
    path = root / "web-deploy.yml"
    worker = os.environ.get("EPIC_USER_JOB")
    if worker:
        job = read_yaml(path)
        require(job["status"] == "running" and job["id"] == worker
                and job["actor"] == actor and job["stage"] == args.stage
                and job["plan_id"] == args.plan_id, "invalid deployment worker")
        try:
            require(actor in policy.protected, "administrator only")
            data, work, plan_id = web_scope(args, root, policy)
            require(plan_id == job["plan_id"], "plan changed")
            deploy(root, ansible, data, work, args.stage == "check")
        except Exception:
            write_yaml(path, dict(job, status="failed"))
            raise
        write_yaml(path, dict(job, status="success"))
        return

    require(actor in policy.protected, "administrator only")
    previous = web_job(root)
    require(previous.get("status") != "running", "registry busy")
    data, work, plan_id = web_scope(args, root, policy)
    runnable = has_tasks(work) or work["deferral_changed"]
    if args.stage == "plan":
        print(json.dumps(dict(plan_id=plan_id, runnable=runnable, **work)))
        return
    require(runnable and args.plan_id == plan_id, "plan changed")
    if args.stage == "apply":
        require(previous.get("stage") == "check" and previous["status"] == "success"
                and previous["actor"] == actor and previous["plan_id"] == plan_id,
                "check required")

    job = dict(id=secrets.token_hex(12), actor=actor, stage=args.stage, status="running",
               revision=args.revision, defer=work["deferred_hosts"], resume=sorted(args.resume), plan_id=plan_id,
               started=dt.datetime.now(dt.timezone.utc).isoformat())
    cmd = ["/usr/bin/systemd-run", "--quiet", "--collect", "--service-type=exec",
           "--unit=epic-user-web-" + job["id"], "--setenv=EPIC_USER_JOB=" + job["id"],
           "--setenv=SUDO_USER=" + actor, "/usr/local/sbin/epic-user", "web-deploy",
           args.stage, "--revision", str(args.revision), "--plan-id", plan_id]
    for host in args.defer:
        cmd.extend(["--defer", host])
    for host in args.resume:
        cmd.extend(["--resume", host])
    # The worker waits on this same lock until the parent publishes the job.
    subprocess.run(cmd, check=True, timeout=12)
    write_yaml(path, job)
    audit(root, "web-" + args.stage, revision=args.revision,
          job=job["id"], defer=job["defer"], resume=job["resume"])
    print(json.dumps(job))


def parser():
    """Explain permissions, side effects and concrete command examples at every level."""
    cli = argparse.ArgumentParser(
        prog="epic-user",
        description="从控制节点管理 EPIC 用户、主机权限和账户有效期。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""权限
  两类管理员均可直接查看 /srv/epic/registry/ 下的 YAML 和操作日志。
  使用 sudo 运行管理命令。init 和 migrate 仅限超级管理员。
  业务管理员只能修改普通用户，管理员名单由超级管理员通过 Ansible 维护。

常用流程
  sudo epic-user list --group EPIC-RL
  sudo epic-user show visitor
  sudo epic-user plan
  sudo epic-user check
  sudo epic-user apply --revision 12

编辑先保存到清单，apply 才会部署。ood-passwd 和 expire 可立即生效。
运行 epic-user <命令> --help 查看参数、权限及示例。""",
    )
    commands = cli.add_subparsers(dest="command", title="命令", metavar="COMMAND", required=True)

    def command(name, summary, effects, example, *, admin_only=False):
        """Build consistent subcommand help with a permission note and an example."""
        role = "仅超级管理员" if admin_only else "业务管理员和超级管理员"
        return commands.add_parser(
            name, help=summary, description=f"{summary}\n\n{effects}",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog=f"执行权限  {role}\n示例      sudo epic-user {name} {example}".rstrip(),
        )

    init = command("init", "首次导入旧版 Ansible 清单",
                   "读取同一版本的 users.yml 和 slurm_partitions.yml。已有清单时拒绝覆盖。"
                   "已初始化的 JSON 清单请改用 migrate。", "/root/epic-legacy", admin_only=True)
    init.add_argument("legacy_dir", type=Path, help="包含两份旧 YAML 的备份目录")
    init.add_argument("--adopt", action="store_true",
                      help="将已核实与线上一致的配置标为已部署，跳过首次全量同步")
    migration = command("migrate", "将现有 JSON 清单转换为 YAML 并校准只读权限",
                        "保留版本号、待部署记录和历史快照。原 JSON 移至相邻的私有备份目录。"
                        "已有 YAML 时可重跑校准权限。不执行 Ansible。", "--check", admin_only=True)
    migration.add_argument("--check", action="store_true", help="预检文件、冲突及管理员组 ACL，不变更清单")

    listing = command("list", "列出期望清单中的用户", "各筛选条件取交集。结果不代表线上已经生效。",
                      "--group EPIC-RL --right slurm --host epic-cluster-compute-rtx4070-01")
    listing.add_argument("--group", help="Linux 附加组名，区分大小写")
    listing.add_argument("--account", help="Slurm 记账账户名")
    listing.add_argument("--host", help="完整计算节点名，可搭配 --right 使用")
    listing.add_argument("--right", choices=RIGHTS, help="仅显示具有该权限的有效用户")
    dates = listing.add_mutually_exclusive_group()
    dates.add_argument("--expired", action="store_true", help="仅显示已自然到期的账户")
    dates.add_argument("--expiring", type=int, metavar="DAYS", help="未来指定天数内到期的有效账户")

    expire = command("expire", "处理已部署清单中到期的账户",
                     "立即回收访问、移除 OOD 密码并取消仍在排队的作业，保留正在运行的作业。"
                     "未部署的续期不会生效。", "--check")
    expire.add_argument("--check", action="store_true", help="预览回收范围，不写入账户或取消作业")
    defer_help = "持续延后指定计算节点的本地操作，可重复。控制节点的授权仍会处理"
    resume_help = "恢复指定延后节点并补齐积压任务，可重复。仅成功部署后生效"
    web = command("web-deploy", "用户管理页面的增量部署入口",
                  "仅限已配置的管理员。检查和部署在后台运行，部署要求同一人已检查相同计划。",
                  "plan --revision 12")
    web.add_argument("stage", choices=("plan", "check", "apply"), help="预览、检查或部署")
    web.add_argument("--revision", required=True, type=int, help="清单版本号")
    web.add_argument("--plan-id", help="预览返回的计划标识，检查和部署时必填")
    web.add_argument("--defer", action="append", default=[], metavar="COMPUTE_HOST", help=defer_help)
    web.add_argument("--resume", action="append", default=[], metavar="COMPUTE_HOST", help=resume_help)
    expire.add_argument("--defer", action="append", default=[], metavar="COMPUTE_HOST", help=defer_help)
    history = command("history", "查看最近的操作记录", "按时间顺序输出 JSONL 记录。", "--last 5")
    history.add_argument("--last", type=int, default=20, help="显示最后 N 条记录，默认 20")
    command("validate", "校验用户清单", "检查身份、权限、日期和引用，不连接计算节点。", "")
    passwd = command("ood-passwd", "交互式设置普通用户的 OOD 密码",
                     "只允许已部署且有效的普通账户。立即生效，密码由终端提示输入。", "visitor")
    passwd.add_argument("name", help="目标普通用户的 Linux 用户名")

    edits = {
        "show": ("查看单个用户", "显示已保存的授权和当前状态，不修改清单。", "visitor"),
        "add": ("创建普通用户记录", "默认永久有效，未列出的计算节点不授权。",
                "visitor --uid 10901 --account epic-rl --groups EPIC-RL --valid-days 90"),
        "edit": ("修改用户授权或组织", "未指定的字段和主机保持原值。仅超级管理员可编辑管理员的资源权限，任免由 administrators.yml 管理。",
                 "visitor --access epic-cluster-compute-rtx4070-01=ssh,slurm"),
        "disable": ("人工停用账户", "部署后撤销登录和分区权限，保留数据和 UID。不能停用管理员。活动作业可能阻止撤销。", "visitor"),
        "enable": ("恢复人工停用的账户", "不会延长有效期。恢复后需另行设置 OOD 密码。", "visitor"),
        "renew": ("调整用户有效期", "不会解除人工停用。管理员账户必须永久有效。", "visitor --days 90"),
    }
    for action, (summary, effects, example) in edits.items():
        if action != "show":
            effects += " 仅保存清单，检查并执行 apply 后生效。"
        sub = command(action, summary, effects, example)
        if action != "show":
            sub.add_argument("--revision", type=int, help="仅在清单版本未变化时保存")
        sub.add_argument("name", help="Linux 用户名")
        if action in ("add", "renew"):
            validity = sub.add_mutually_exclusive_group(required=action == "renew")
            validity.add_argument("--expires", metavar="YYYY-MM-DD",
                                  help="首个不可用日，按北京时间计算，须晚于今天")
            validity.add_argument("--valid-days" if action == "add" else "--days",
                                  dest="days", type=int, metavar="N",
                                  help="从今天起有效 N 天" if action == "add"
                                  else "从今天和原截止日中较晚的一天延长 N 天")
            validity.add_argument("--permanent", action="store_true", help="设为永久有效")
        if action == "add":
            sub.add_argument("--uid", type=int, required=True, help="未使用的 10000–19999，私有 GID 与 UID 相同")
        if action in ("edit", "add"):
            sub.add_argument("--account", required=action == "add", help="Slurm 记账账户，不自动授予分区权")
            sub.add_argument("--groups", help="逗号分隔的完整 Linux 附加组列表，空字符串清空")
            sub.add_argument("--access", action="append", default=[], metavar="HOST=RIGHTS",
                             help="替换一台主机的全部授权，可重复。可用 ssh、slurm、ssh,slurm 或 none")
    stages = {
        "plan": ("预览配置差异和执行范围", "只比较清单与已部署快照，不连接节点。", ""),
        "check": ("使用 Ansible 检查部署", "读取实际状态，不发布修改或推进基线。", "--full"),
        "apply": ("部署清单并更新基线", "执行所有已保存的变更和重试任务，可能撤权或取消到期用户的排队作业。",
                  "--revision 12"),
    }
    for action, (summary, effects, example) in stages.items():
        sub = command(action, summary, effects, example)
        sub.add_argument("--full", action="store_true", help="处理全部用户，继续跳过已延后节点")
        sub.add_argument("--defer", action="append", default=[], metavar="COMPUTE_HOST", help=defer_help)
        sub.add_argument("--resume", action="append", default=[], metavar="COMPUTE_HOST", help=resume_help)
        if action == "apply":
            sub.add_argument("--revision", type=int, help="仅当当前版本与已审阅的 plan 版本相同时才部署")
    return cli


def run(args, root, ansible):
    """Serialize reads, edits and deployments with a single controller lock."""
    import fcntl

    policy = Policy(ansible)
    current = root / "registry.yml"
    baseline = root / "applied.yml"
    action = args.command
    if action in ("init", "migrate"):
        require(os.environ.get("SUDO_USER", "root") in policy.superadmins,
                "superadministrator only")
    if action == "init":
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(root.is_dir() and not root.is_symlink(), "expected an initialized registry directory")
    pinned_edit = action not in ("apply", "web-deploy") and getattr(args, "revision", None) is not None
    nonblocking = pinned_edit or (action == "web-deploy" and not os.environ.get("EPIC_USER_JOB"))
    with (root / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
        except BlockingIOError:
            raise ValueError("registry busy; retry after deployment") from None
        if action == "migrate":
            convert_registry(root, policy, args.check)
            return
        require(not registry_paths(root, "json"), "legacy JSON found: run sudo epic-user migrate")
        if action == "web-deploy":
            web_deploy(args, root, ansible, policy)
            return
        if action == "init":
            require(not current.exists() and not baseline.exists(), "registry already initialized")
            data = migrate(args.legacy_dir, policy)
            policy.validate(data)
            reader_acl(root)
            write_yaml(current, data)
            if args.adopt:
                write_yaml(baseline, data)
                snapshot_dir(root)
                write_yaml(root / "snapshots/1.yml", data)
            audit(root, action, adopted=args.adopt)
            print(f"Imported {len(data['cluster_users'])} users")
            return

        day = today()
        automatic = action == "expire"
        if automatic and not baseline.exists():
            print("No deployed registry.")
            return
        data = read_yaml(baseline if automatic else current)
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
            applied = read_yaml(baseline) if baseline.exists() else None
            if applied:
                policy.validate(applied)
            work = prepare_deployment(root, policy, data, applied, day, args)
            if work is None:
                return
            print(json.dumps(dict(revision=data["revision"], changes=changes(data, applied),
                                  **work), indent=2), flush=True)
            if action != "plan":
                deploy(root, ansible, data, work, action == "check" or (automatic and args.check))
        else:
            if pinned_edit:
                require(args.revision == data["revision"], "revision changed; reload before editing")
            before = copy.deepcopy(users.get(args.name))
            edit(args, data, policy, day)
            policy.validate(data)
            after = by_name(data["cluster_users"])[args.name]
            if before == after:
                print("Unchanged")
                return
            data["revision"] += 1
            write_yaml(current, data)
            audit(root, action, revision=data["revision"], before=before, after=after)
            print(f"Saved revision {data['revision']}. Run epic-user plan before apply.")


if __name__ == "__main__":
    os.umask(0o077)
    args = parser().parse_args()
    try:
        require(os.geteuid() == 0, "run via sudo on the controller")
        run(args, REGISTRY, ANSIBLE)
    except (ValueError, KeyError, OSError, OverflowError, yaml.YAMLError, subprocess.SubprocessError) as error:
        sys.exit(f"epic-user: {error}")
