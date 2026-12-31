"""Local regression tests. No mounts or cluster accounts are required."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import yaml

ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"
if sys.platform == "linux":
    import jinja2
    sys.path.insert(0, str(ANSIBLE / "roles/workspace/library"))
    import epic_workspace as ws


class WorkspaceDeploymentTests(unittest.TestCase):
    def test_explicit_rollout_after_identity(self):
        enabled = [p.stem for p in (ANSIBLE / "inventory/host_vars").glob("*.yml")
                   if yaml.safe_load(p.read_text(encoding="utf8")).get("workspace_enabled")]
        self.assertEqual(enabled, ["epic-cluster-compute-3090-01"])
        shared = [p.stem for p in (ANSIBLE / "inventory/host_vars").glob("*.yml")
                  if yaml.safe_load(p.read_text(encoding="utf8")).get("workspace_shared_cache_enabled")]
        self.assertEqual(shared, enabled)
        roles = yaml.safe_load((ANSIBLE / "playbooks/users.yml").read_text())[0]["roles"]
        self.assertEqual(roles[0], "identity")
        self.assertEqual(roles[1]["role"], "workspace")
        self.assertIn("default(false)", roles[1]["when"])


@unittest.skipUnless(sys.platform == "linux", "Linux filesystem semantics")
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_cache_members_follow_the_full_registry(self):
        tasks = yaml.safe_load((ANSIBLE / "roles/workspace/tasks/main.yml").read_text())
        env = jinja2.Environment()
        env.filters.update(zip=zip, bool=bool)
        alice = dict(name="alice", uid=10001, gid=10001, disabled=False)
        bob = dict(name="bob", uid=10002, gid=10002, disabled=False)
        users = [bob, alice, dict(name="disabled", disabled=True)]
        members = env.compile_expression(tasks[0]["vars"]["members"].strip()[2:-2])(
            cluster_users=users, identity_users=[alice])
        select = env.compile_expression(tasks[0]["epic_workspace"]["cache_users"].strip()[2:-2])
        self.assertEqual(select(members=members, workspace_shared_cache_enabled=True),
                         [("bob", 10002, 10002), ("alice", 10001, 10001)])
        self.assertEqual(select(members=members, omit="omit"), "omit")

    def test_cache_preflight_before_group_creation(self):
        with patch.object(ws, "check_mount"), patch.object(ws, "cache_group", return_value=None), \
                patch.object(ws.shutil, "which", return_value=True), patch.object(ws.subprocess, "run") as run:
            plan = ws.reconcile(self.root, [], [], True, cache_users=[])
            self.assertTrue(plan["cache_group_changed"])
            self.assertEqual(plan["cache_acl_changes"], 2)
            self.assertFalse(list(self.root.iterdir()))
            (self.root / "shared").symlink_to(self.root)
            with self.assertRaises(ValueError):
                ws.reconcile(self.root, [], [], False, cache_users=[])
            run.assert_not_called()

    def test_shared_cache_idempotence_and_opt_out(self):
        group = SimpleNamespace(gr_gid=987, gr_mem=["alice"])
        rows = list(ws.layout([], [], group.gr_gid))
        for cache in ws.CACHES:
            self.assertIn((cache, 0, group.gr_gid, 0o2770), rows)
        for name, _, _, mode in rows:
            (self.root / name).mkdir()
            (self.root / name).chmod(mode)
        original_stat = Path.lstat

        def as_root(path):
            entry = list(original_stat(path))
            entry[4:6] = [0, group.gr_gid if str(path.relative_to(self.root)) in ws.CACHES else 0]
            return os.stat_result(entry)

        with patch.object(ws, "check_mount"), patch.object(ws, "cache_group", return_value=group), \
                patch.object(ws, "check_identity"), patch.object(ws.shutil, "which", return_value=True), \
                patch.object(Path, "lstat", as_root), patch.object(ws.os, "chown"), \
                patch.object(ws.subprocess, "check_output", return_value="\n".join(ws.CACHE_ACL)), \
                patch.object(ws.subprocess, "run") as run:
            result = ws.reconcile(self.root, [], [], False, cache_users=[("alice", 10001, 10001)])
            self.assertFalse(any(result.values()))
            run.assert_not_called()
            ws.reconcile(self.root, [], [], False, cache_users=[])
            run.assert_called_once_with(["gpasswd", "--members", "", ws.CACHE_GROUP], check=True)
            ws.reconcile(self.root, [], [], False)
            for cache in ws.CACHES:
                self.assertEqual((self.root / cache).stat().st_mode & 0o7777, 0o700)

    def test_profile_cache_selection(self):
        env = jinja2.Environment()
        env.filters["bool"] = bool
        source = (ANSIBLE / "roles/workspace/templates/epic-workspace.sh.j2").read_text()
        template = env.from_string(source.replace("/workspace", str(self.root)))
        home = self.root / "users/alice"
        home.mkdir(parents=True)
        for cache in ws.CACHES:
            (self.root / cache).mkdir(parents=True)

        def profile(enabled=True, uid=10001, groups="alice epic-workspace-cache"):
            script = """
            id() {
                case "$1" in
                    -un) echo alice ;;
                    -u) echo "$uid" ;;
                    -Gn) echo "$groups" ;;
                esac
            }
            """ + template.render(workspace_shared_cache_enabled=enabled) + """
            echo "$PIP_CACHE_DIR $CONDA_PKGS_DIRS $CONDA_ALWAYS_COPY $CONDA_ENVS_PATH"
            """
            return subprocess.check_output(["/bin/sh", "-c", script], text=True,
                                           env={"uid": str(uid), "groups": groups}).split()

        private = [str(home / ".cache/pip"), str(home / ".cache/conda/pkgs"), str(home / "envs")]
        self.assertEqual(profile(), [str(self.root / cache) for cache in ws.CACHES] + ["true", str(home / "envs")])
        self.assertEqual(profile(False), private)
        self.assertEqual(profile(uid=0), [])
        self.assertEqual(profile(groups="alice"), private)
        (self.root / "shared/conda/pkgs").rmdir()
        self.assertEqual(profile(), [str(self.root / "shared/pip"), *private[1:]])

    def test_mount_required_even_if_directory_exists(self):
        with self.assertRaisesRegex(ValueError, "mounted filesystem"):
            ws.reconcile(self.root, [], [], False)
        self.assertFalse(list(self.root.iterdir()))

    def test_layout_is_per_user_and_per_group(self):
        rows = list(ws.layout([("alice", 10000, 10000)], [{"name": "g", "gid": 20001}]))
        self.assertIn(("users", 0, 0, 0o755), rows)
        self.assertIn(("groups", 0, 0, 0o755), rows)
        self.assertIn(("users/alice", 10000, 10000, 0o700), rows)
        self.assertIn(("groups/g", 0, 20001, 0o2750), rows)
        self.assertIn(("groups/g/datasets", 0, 20001, 0o3770), rows)
        self.assertIn(("shared/conda/pkgs", 0, 0, 0o755), rows)
        self.assertIn(("shared/wheels", 0, 0, 0o755), rows)

    def test_check_mode_and_foreign_owner(self):
        with patch.object(ws, "check_mount"), patch.object(ws, "check_identity"):
            result = ws.reconcile(self.root, [("test", 10000, 10000)], [], True)
            self.assertEqual(result["private_creations"], len(ws.PRIVATE))
            self.assertFalse(list(self.root.iterdir()))
            (self.root / "users").mkdir()
            (self.root / "users/test").mkdir()
            with self.assertRaisesRegex(ValueError, "owner"):
                ws.reconcile(self.root, [("test", 10001, 10001)], [], False)
            self.assertFalse((self.root / "shared").exists())

    def test_link_at_managed_parent_stops_before_changes(self):
        (self.root / "groups").symlink_to(self.root)
        with patch.object(ws, "check_mount"), self.assertRaises(ValueError):
            ws.reconcile(self.root, [], [], False)
        self.assertFalse((self.root / "users").exists())

    def test_private_skeleton_is_create_only_and_no_follow(self):
        def prepare(apply):
            return ws.private_dirs(self.root, os.geteuid(), os.getegid(), apply)
        self.assertEqual(prepare(False), len(ws.PRIVATE))
        self.assertFalse(list(self.root.iterdir()))
        self.assertEqual(prepare(True), len(ws.PRIVATE))
        (self.root / "projects/demo").write_text("keep")
        (self.root / "projects").chmod(0o750)
        self.assertEqual(prepare(True), 0)
        self.assertEqual((self.root / "projects/demo").read_text(), "keep")
        self.assertEqual((self.root / "projects").stat().st_mode & 0o777, 0o750)
        (self.root / ".cache/conda").rename(self.root / "saved")
        (self.root / ".cache/conda").symlink_to(self.root / "projects")
        with self.assertRaisesRegex(ValueError, "conda"):
            prepare(True)
        self.assertFalse((self.root / "projects/pkgs").exists())
