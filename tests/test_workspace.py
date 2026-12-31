"""Local regression tests. No mounts or cluster accounts are required."""

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"
if sys.platform == "linux":
    sys.path.insert(0, str(ANSIBLE / "roles/workspace/library"))
    import epic_workspace as ws


class WorkspaceDeploymentTests(unittest.TestCase):
    def test_explicit_rollout_after_identity(self):
        enabled = [p.stem for p in (ANSIBLE / "inventory/host_vars").glob("*.yml")
                   if yaml.safe_load(p.read_text(encoding="utf8")).get("workspace_enabled")]
        self.assertEqual(enabled, ["epic-cluster-compute-3090-01"])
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
