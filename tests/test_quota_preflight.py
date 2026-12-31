"""Run the quota play against local fixtures without mounting any devices."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"


@unittest.skipUnless(shutil.which("ansible-playbook"), "requires ansible-core")
class QuotaPreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        (self.work / "hosts.ini").write_text(
            "[compute_nodes]\nfixture ansible_connection=local ansible_become=false\n"
        )
        for tool, script in {
            "findmnt": """
                case "$4" in
                    /home) echo '/home 252:2' ;;
                    /workspace) echo "$WORKSPACE_MOUNT" ;;
                    *) exit 2 ;;
                esac
            """,
            "quotaon": """
                [ "$1" = -pu ] || exit 2
                echo 'quotaon: Cannot stat() mounted device tmpfs' >&2
                if [ "$2" = /workspace ] && [ "$DISABLED" = yes ]; then
                    echo 'Mountpoint (or device) /workspace not found or has no quota enabled.' >&2
                    exit 0
                fi
                echo "user quota on $2 (/dev/example) is on"
                exit 1
            """,
        }.items():
            path = self.work / tool
            path.write_text("#!/bin/sh\n" + script)
            path.chmod(0o700)

    def run_check(self, mount="/workspace 8:1", disabled="no", paths=("/home", "/workspace")):
        args = ["ansible-playbook", "-i", "hosts.ini", str(ANSIBLE / "playbooks/disk_quotas.yml"),
                "--check", "--tags", "quota_preflight"]
        if paths:
            args.extend(["-e", json.dumps({"disk_quotas": [{"filesystem": p} for p in paths]})])
        env = dict(os.environ, PATH=str(self.work) + os.pathsep + os.environ["PATH"],
                   ANSIBLE_CONFIG=str(ANSIBLE / "ansible.cfg"), WORKSPACE_MOUNT=mount,
                   DISABLED=disabled)
        result = subprocess.run(args, cwd=self.work, env=env, capture_output=True,
                                text=True, timeout=60)
        self.assertNotIn("Set quota grace periods", result.stdout)
        self.assertNotIn("Install the OOD quota collector", result.stdout)
        return result.returncode, result.stdout + result.stderr

    def test_enabled_with_nonzero_status_and_tmpfs_warning(self):
        rc, output = self.run_check()
        self.assertEqual(rc, 0, output)
        self.assertIn("Require active user quotas", output)
        self.assertIn("changed=0", output)

    def test_prerequisite_errors_are_distinct(self):
        for options, message in [
            ({"disabled": "yes"}, "/workspace 已挂载"),
            ({"mount": "/ 252:1"}, "/workspace 必须是实际挂载点"),
            ({"mount": "/workspace 252:2"}, "多个挂载点共用"),
            ({"paths": ()}, "声明 disk_quotas"),
        ]:
            with self.subTest(options=options):
                rc, output = self.run_check(**options)
                self.assertNotEqual(rc, 0, output)
                self.assertIn(message, output)
