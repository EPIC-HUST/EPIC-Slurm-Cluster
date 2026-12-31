"""Run Slurm verification against a disposable, local-only Ansible inventory."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROLE = Path(__file__).resolve().parents[1] / "ansible/roles/slurm"


@unittest.skipUnless(shutil.which("ansible-playbook"), "requires ansible-core")
class SlurmLimitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        (self.work / "hosts.ini").write_text(
            "[controllers]\ncontrol\n[compute_nodes]\ngpu2\ngpu1\n"
            "[all:vars]\nansible_connection=local\nslurm_gpu_count=1\n"
        )
        # Exercise the real loops, retries and assertions without Slurm binaries.
        tasks = yaml.safe_load((ROLE / "tasks/verify.yml").read_text())
        replies = {
            "slurmdbd_ping": "is UP",
            "slurm_controller_ping": "is UP",
            "slurm_registered_nodes": "Version=25 SlurmdStartTime=now Gres=gpu:1",
            "slurm_registered_partitions": "PartitionName={{ item }} Nodes={{ item }} Default=NO",
        }
        for task in tasks:
            if "ansible.builtin.command" in task:
                task["ansible.builtin.command"]["argv"] = ["/bin/echo", replies[task["register"]]]
        (self.work / "verify.yml").write_text(yaml.safe_dump(tasks))

        main = yaml.safe_load((ROLE / "tasks/main.yml").read_text())
        verify = next(t for t in main if t.get("ansible.builtin.import_tasks") == "verify.yml")
        check = {
            "ansible.builtin.assert": {"that": [
                "slurm_registered_nodes.results | map(attribute='item') | list == expected",
                "slurm_registered_partitions.results | map(attribute='item') | list == expected",
            ]},
            "when": "inventory_hostname in groups['controllers']",
        }
        play = dict(hosts="all", gather_facts=False, become=False, tasks=[verify, check])
        (self.work / "play.yml").write_text(yaml.safe_dump([play]))

    def test_verification_scope(self):
        for limit, expected in [
            (None, ["gpu1", "gpu2"]),
            ("all:!gpu2", ["gpu1"]),
            ("controllers,gpu2", ["gpu2"]),
            ("controllers", []),
        ]:
            with self.subTest(limit=limit):
                args = ["ansible-playbook", "-i", "hosts.ini", "play.yml",
                        "-e", json.dumps({"expected": expected})]
                if limit:
                    args.extend(["--limit", limit])
                result = subprocess.run(args, cwd=self.work, capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("control ", result.stdout)
