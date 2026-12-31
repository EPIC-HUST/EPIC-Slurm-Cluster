#!/usr/bin/python
"""Reconcile one local work disk in one SSH round trip, without walking user data."""

from contextlib import contextmanager, nullcontext
import grp
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import tempfile


ROOT = Path("/workspace")
CACHE_GROUP = "epic-workspace-cache"
CACHES = ("shared/pip", "shared/conda/pkgs")
BY_USER = "shared/conda/by-user"
ROOT_PKGS = "/root/.conda/pkgs"
CONFIGS = (("root/.config/pip/pip.conf", "pip_root", 0o600),
           ("etc/pip.conf", "pip_system", 0o644),
           ("etc/conda/condarc.d/epic-workspace.yaml", "conda_system", 0o644))
CACHE_ACL = ("user::rwx", "group::rwx", "other::---",
             "default:user::rwx", "default:group::rwx", "default:other::---")
PRIVATE = ("projects", "envs", ".cache", ".cache/pip", ".cache/conda", ".cache/conda/pkgs")


def check_mount(root):
    st = root.lstat()
    if not stat.S_ISDIR(st.st_mode) or not root.is_mount() or root.stat().st_dev == root.parent.stat().st_dev:
        raise ValueError(f"{root} must be a separate mounted filesystem")
    if st.st_uid != 0 or st.st_mode & 0o022 or os.statvfs(root).f_flag & os.ST_RDONLY:
        raise ValueError(f"{root} must be a writable mount owned by root without group or public write access")


def check_identity(name, uid, gid, check):
    if not name or name in (".", "..") or "/" in name or gid <= 0 or (uid is not None and uid <= 0):
        raise ValueError(f"Invalid workspace identity: {name!r}")
    try:
        if grp.getgrnam(name).gr_gid != gid:
            raise ValueError(f"Group ID mismatch: {name}")
        if uid is not None:
            entry = pwd.getpwnam(name)
            if (entry.pw_uid, entry.pw_gid) != (uid, gid):
                raise ValueError(f"User ID mismatch: {name}")
    except KeyError:
        # users.yml --check can predict identities not yet created by the role.
        if not check:
            raise ValueError(f"Missing local identity: {name}") from None


def layout(users, groups, cache_gid=None, close_caches=False):
    for path in ("users", "groups", "shared", "shared/wheels", "shared/conda"):
        yield path, 0, 0, 0o755
    if cache_gid is None:
        yield "shared/conda/pkgs", 0, 0, 0o755
    else:
        yield BY_USER, 0, 0, 0o755
        for path in CACHES:
            yield path, 0, cache_gid, 0o700 if close_caches else 0o2770
    for group in groups:
        base = "groups/" + group["name"]
        yield base, 0, group["gid"], 0o2750
        for sub in ("datasets", "models"):
            yield base + "/" + sub, 0, group["gid"], 0o3770
    for name, uid, gid in users:
        yield "users/" + name, uid, gid, 0o700


@contextmanager
def as_user(uid, gid):
    # Never create paths under a user-writable directory as root.
    old_uid, old_gid = os.geteuid(), os.getegid()
    try:
        os.setegid(gid)
        os.seteuid(uid)
        yield
    finally:
        os.seteuid(old_uid)
        os.setegid(old_gid)


def private_dirs(base, uid, gid, apply):
    """Open each component independently. Preserve users' own modes and contents."""
    missing = []
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_PATH
    # Read-only preflight must work even when the base needs its mode repaired.
    with as_user(uid, gid) if apply else nullcontext():
        for sub in PRIVATE:
            fd = os.open(base, flags)
            try:
                for part in sub.split("/"):
                    try:
                        child = os.open(part, flags, dir_fd=fd)
                    except FileNotFoundError:
                        missing.append(sub)
                        if not apply:
                            break
                        os.mkdir(part, 0o700, dir_fd=fd)
                        child = os.open(part, flags, dir_fd=fd)
                    os.close(fd)
                    fd = child
            except OSError as exc:
                raise ValueError(f"Cannot prepare {base / sub}: {exc}") from exc
            finally:
                os.close(fd)
    return len(missing)


def cache_group():
    try:
        group = grp.getgrnam(CACHE_GROUP)
    except KeyError:
        return None
    if not 0 < group.gr_gid < 1000 or any(p.pw_gid == group.gr_gid for p in pwd.getpwall()):
        raise ValueError(f"{CACHE_GROUP} must be a dedicated supplementary system group")
    return group


def cache_links(directory, members):
    """Only manage root-owned aliases in the dedicated directory, never their targets."""
    desired = {name: "../pkgs" for name in members or ()}
    if members is not None:
        desired["root"] = ROOT_PKGS
    stale = []
    if directory.exists():
        for path in directory.iterdir():
            st = path.lstat()
            target = ROOT_PKGS if path.name == "root" else "../pkgs"
            if (not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", path.name) or
                    not stat.S_ISLNK(st.st_mode) or st.st_uid or os.readlink(path) != target):
                raise ValueError(f"Unexpected Conda cache alias: {path}")
            if path.name not in desired:
                stale.append(path)
            else:
                del desired[path.name]
    return desired, stale


def check_dirs(base, relative):
    parent = base
    for part in Path(relative).parts:
        parent /= part
        try:
            st = parent.lstat()
        except FileNotFoundError:
            break
        if not stat.S_ISDIR(st.st_mode) or st.st_uid or st.st_mode & 0o022:
            raise ValueError(f"Unsafe configuration directory: {parent}")


def root_cache_plan(base):
    relative = ROOT_PKGS.lstrip("/")
    check_dirs(base, relative)
    pkgs = base / relative
    if not pkgs.exists() or stat.S_IMODE(pkgs.lstat().st_mode) != 0o700:
        return pkgs


def config_plan(base, params, enabled):
    """Create only missing files. Refuse unrelated settings and untrusted parents."""
    changes = []
    # Remove the root override last when disabling the system-wide pip cache.
    for relative, key, mode in CONFIGS if enabled else reversed(CONFIGS):
        path = base / relative
        content = params[key].encode()
        check_dirs(base, Path(relative).parent)
        try:
            st = path.lstat()
        except FileNotFoundError:
            if enabled:
                changes.append((path, content, mode))
            continue
        if (not stat.S_ISREG(st.st_mode) or st.st_uid or st.st_mode & 0o022 or
                path.read_bytes() != content):
            raise ValueError(f"Refusing to replace unmanaged configuration: {path}")
        if not enabled:
            changes.append((path, None, mode))
    return changes


def apply_configs(changes):
    for path, content, mode in changes:
        if content is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700 if mode == 0o600 else 0o755)
        with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
            tmp.write(content)
            tmp.flush()
            os.fchmod(tmp.fileno(), mode)
            os.link(tmp.name, path)  # Atomic, and never overwrite an existing file.


def reconcile(root, users, groups, check, cache_users=None, configs=None):
    check_mount(root)
    for group in groups:
        check_identity(group["name"], None, group["gid"], check)
    for name, uid, gid in users:
        check_identity(name, uid, gid, check)

    group = cache_group()
    cache_gid = group.gr_gid if group else None
    close_caches = cache_users is None and group is not None
    group_changed = False
    acl_changes = []
    members = None
    if cache_users is not None:
        for name, uid, gid in cache_users:
            if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", name) or name in ("root", "administrator"):
                raise ValueError(f"Invalid Conda cache identity: {name!r}")
            check_identity(name, uid, gid, check)
        for tool in ("groupadd", "gpasswd", "getfacl", "setfacl"):
            if not shutil.which(tool):
                raise ValueError(f"Missing required cache management tool: {tool}")
        members = sorted(name for name, _, _ in cache_users)
        group_changed = group is None or sorted(group.gr_mem) != members
        # A new system group's GID is allocated only after all preflight checks.
        if group is None:
            cache_gid = -1

    # All managed parents are root-owned. Refuse unsafe ancestors before
    # looking below them, including any bind to a different filesystem.
    device = root.stat().st_dev
    changes = []
    missing = set()
    for relative, uid, gid, mode in layout(users, groups, cache_gid, close_caches):
        path = root / relative
        try:
            st = path.lstat()
        except FileNotFoundError:
            if close_caches and (relative in CACHES or relative == BY_USER):
                continue
            missing.add(path)
        else:
            if not stat.S_ISDIR(st.st_mode) or st.st_dev != device or st.st_uid != uid:
                raise ValueError(f"Unexpected type, filesystem or owner: {path}")
            # Never republish a formerly group-writable cache as trusted data.
            if close_caches and relative in CACHES and st.st_gid != cache_gid:
                continue
            if not uid and mode != 0o3770 and relative not in CACHES and st.st_mode & 0o022:
                raise ValueError(f"Untrusted writable parent: {path}")
            if relative in CACHES and cache_gid is None and st.st_mode & 0o022:
                raise ValueError(f"Untrusted writable cache: {path}")
            if mode == 0o2770:
                acl = subprocess.check_output(["getfacl", "-cp", path], text=True)
                if tuple(acl.strip().splitlines()) != CACHE_ACL:
                    acl_changes.append(path)
            if (st.st_gid, stat.S_IMODE(st.st_mode)) == (gid, mode):
                continue
        if mode == 0o2770 and path in missing:
            acl_changes.append(path)
        changes.append((path, uid, gid, mode))

    aliases = root / BY_USER
    links, stale = cache_links(aliases, members) if cache_gid is not None else ({}, [])
    files = config_plan(Path("/"), configs, members is not None) if configs and cache_gid is not None else []
    root_pkgs = root_cache_plan(Path("/")) if configs and members is not None else None
    private_count = 0
    for name, uid, gid in users:
        base = root / "users" / name
        private_count += len(PRIVATE) if base in missing else private_dirs(base, uid, gid, False)
    if not check:
        if close_caches:
            apply_configs(files)
        if group_changed:
            if group is None:
                subprocess.run(["groupadd", "--system", CACHE_GROUP], check=True)
                cache_gid = grp.getgrnam(CACHE_GROUP).gr_gid
            subprocess.run(["gpasswd", "--members", ",".join(members), CACHE_GROUP], check=True)
        for path, uid, gid, mode in changes:
            if path in missing:
                path.mkdir(mode=0o700)
            os.chown(path, uid, cache_gid if mode == 0o2770 else gid, follow_symlinks=False)
            os.chmod(path, mode)
        for path in acl_changes:
            subprocess.run(["setfacl", "--set=" + ",".join(CACHE_ACL), path], check=True)
        if root_pkgs:
            root_pkgs.mkdir(parents=True, exist_ok=True, mode=0o700)
            root_pkgs.chmod(0o700)
        for path in stale:
            path.unlink()
        for name, target in links.items():
            (aliases / name).symlink_to(target)
        if not close_caches:
            apply_configs(files)
        if private_count:
            for name, uid, gid in users:
                private_dirs(root / "users" / name, uid, gid, True)
    return dict(users=len(users), groups=len(groups), managed_changes=len(changes),
                cache_group_changed=group_changed, cache_acl_changes=len(acl_changes),
                cache_alias_changes=len(links) + len(stale), config_changes=len(files) + bool(root_pkgs),
                private_creations=private_count)


def main():
    from ansible.module_utils.basic import AnsibleModule

    module = AnsibleModule(argument_spec=dict(
        users=dict(type="list", elements="list", required=True),
        groups=dict(type="list", elements="dict", required=True),
        cache_users=dict(type="list", elements="list"),
        pip_root=dict(type="str", required=True),
        pip_system=dict(type="str", required=True),
        conda_system=dict(type="str", required=True),
    ), supports_check_mode=True)
    try:
        os.setgroups([])
        summary = reconcile(ROOT, module.params["users"], module.params["groups"], module.check_mode,
                            module.params["cache_users"], module.params)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        module.fail_json(msg=str(exc))
    module.exit_json(changed=any(value for key, value in summary.items() if key not in ("users", "groups")),
                     summary=summary)


if __name__ == "__main__":
    main()
