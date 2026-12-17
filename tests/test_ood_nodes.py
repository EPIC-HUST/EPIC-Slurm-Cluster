"""Exercise Dashboard snapshots without accessing a controller or a live scheduler."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROLE = Path(__file__).resolve().parents[1] / "ansible/roles/ood_controller"
sys.path.insert(0, str(ROLE / "files"))
import epic_ood_nodes as nodes


def status(allocated="", state="MIXED", gpus=10, shards=40):
    line = (f"NodeName=test CPUAlloc=8 CPUEfctv=32 CPUTot=32 State={state} "
            f"CfgTRES=cpu=32,gres/gpu={gpus},gres/shard={shards} AllocTRES={allocated}")
    return nodes.parse_nodes(line)["test"]


class NodeTests(unittest.TestCase):
    def test_fractional_cards_are_available(self):
        gpu = status("gres/shard=3")["gpu"]
        self.assertEqual(gpu, dict(whole=9, numerator=1, denominator=4, total=10, percent=92.5))
        gpu = status("gres/gpu=3,gres/shard=6")["gpu"]
        self.assertEqual(gpu, dict(whole=5, numerator=1, denominator=2, total=10, percent=55))
        gpu = status("gres/shard=1", gpus=1, shards=2)["gpu"]
        self.assertEqual(gpu, dict(whole=0, numerator=1, denominator=2, total=1, percent=50))
        self.assertEqual(status("gres/gpu=1", gpus=1, shards=2)["gpu"]["whole"], 0)

    def test_unavailable_is_not_idle(self):
        self.assertEqual(status()["cpu"], dict(whole=24, total=32, percent=75))
        self.assertEqual(status()["gpu"], dict(whole=10, total=10, percent=100))
        for state in ("DOWN", "IDLE+DRAIN", "MIXED+DRAIN", "IDLE+NOT_RESPONDING"):
            row = status(state=state)
            self.assertEqual((row["gpu"]["whole"], row["cpu"]["whole"]), (0, 0))
        self.assertIsNone(status(state="UNKNOWN")["gpu"]["whole"])
        self.assertIsNone(status("gres/shard=1", shards=0)["gpu"]["whole"])
        self.assertEqual(status(gpus=0, shards=0)["gpu"]["total"], 0)
        self.assertEqual(nodes.parse_nodes("NodeName=test CPUAlloc=?"), {})

    def test_visible_hosts_are_union_of_deployed_grants(self):
        user = dict(name="alice", disabled=False,
                    access={"a": ["ssh"], "b": ["slurm"], "c": ["slurm", "ssh"], "d": []})
        rows = nodes.visible_nodes(user, [], {"a": status(), "d": status(), "e": status()}, "2026-12-17")
        self.assertEqual([r["host"] for r in rows], ["a", "b", "c"])
        self.assertEqual(rows[1]["state"], "UNKNOWN")
        self.assertEqual(rows[2]["access"], ["ssh", "slurm"])
        self.assertFalse(nodes.visible_nodes(user, ["alice"], {}, "2026-12-17"))
        for changes in (dict(disabled=True), dict(expires_at="2026-12-17")):
            self.assertFalse(nodes.visible_nodes(dict(user, **changes), [], {}, "2026-12-17"))

    @unittest.skipUnless(hasattr(os, "fchown"), "Linux file ownership required")
    def test_publish_is_private_and_replaces_revoked_access(self):
        with tempfile.TemporaryDirectory() as path, patch.object(os, "fchown") as chown:
            directory = Path(path)
            user = dict(name="alice", disabled=False, uid=10001, gid=10001, access={"test": ["ssh"]})
            registry = {"cluster_users": [user]}
            nodes.publish(directory, registry, {"test": status()}, 1000)
            report = directory / "10001.json"
            self.assertEqual(chown.call_args.args[1:], (-1, 10001))
            self.assertEqual(report.stat().st_mode & 0o777, 0o640)
            self.assertEqual(len(json.loads(report.read_text())["nodes"]), 1)
            user["access"] = {}
            nodes.publish(directory, registry, {}, 1050)
            self.assertEqual(json.loads(report.read_text())["nodes"], [])
            nodes.publish(directory, {"cluster_users": []}, {}, 1100)
            self.assertFalse(report.exists())

    def test_activity_layout_is_fixed_and_full_width(self):
        template = (ROLE / "templates/ondemand.yml.j2").read_text(encoding="utf-8")
        layout = yaml.safe_load(template[template.index("dashboard_layout:"):].split("remote_files_enabled:")[0])
        activity = layout["dashboard_layout"]["rows"][1]["columns"]
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity[0]["width"], 12)
        self.assertEqual(activity[0]["widgets"][:3], ["epic_nodes", "epic_my_jobs", "sessions"])
        self.assertNotIn("system_status", template)
