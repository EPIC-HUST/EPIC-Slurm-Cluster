"""Exercise the actual Ansible expiry tasks against disposable Slurm stand-ins."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

import yaml


ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"
FAKE = """#!/usr/bin/python3
from pathlib import Path
import sys
cmd = Path(sys.argv[0])
state = cmd.parent / 'limit'
args = sys.argv[1:]
with (cmd.parent / 'calls').open('a') as out:
    print(cmd.name, *args, file=out)
if cmd.name == 'sacctmgr':
    if 'show' in args:
        print('alice|epic-rl|node1|' + state.read_text())
    else:
        assert 'Name=alice' in args and 'Partition=node1' in args
        assert args[-1] in ('MaxSubmitJobs=0', 'MaxSubmitJobs=-1')
        state.write_text('0' if args[-1].endswith('=0') else '')
elif cmd.name == 'squeue':
    assert '--states=PENDING' in args and '--user=alice' in args
    print('alice')
elif cmd.name == 'scancel':
    assert args == ['--ctld', '--state=PENDING', '--user=alice']
else:
    raise AssertionError(cmd)
"""


@unittest.skipUnless(shutil.which("ansible-playbook"), "requires a Linux Ansible controller")
class ExpiryRoleTests(unittest.TestCase):
    """Run the non-check branches with no cluster inventory or real Slurm commands."""

    def test_freeze_pending_cancel_and_thaw(self):
        """Freeze before cancellation. Restore submission without cancelling again."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = yaml.safe_load((ANSIBLE / "roles/slurm_associations/tasks/expiry.yml").read_text())
            for name in ("sacctmgr", "squeue", "scancel"):
                (root / name).write_text(FAKE)
                (root / name).chmod(0o700)
            for task in tasks:
                if "ansible.builtin.assert" in task:
                    continue
                argv = task["ansible.builtin.command"]["argv"]
                binary = Path(argv[0]).name
                self.assertIn(binary, ("sacctmgr", "squeue", "scancel"))
                argv[0] = str(root / binary)
            (root / "limit").write_text("")
            plays = [dict(hosts="localhost", gather_facts=False, connection="local",
                          vars=dict(expiry_users=["alice"], expiry_limit=limit,
                                    slurm_cluster_name="epic"), tasks=tasks)
                     for limit in (0, -1)]
            (root / "verify.yml").write_text(yaml.safe_dump(plays))
            result = subprocess.run(
                ["ansible-playbook", "-i", "localhost,", "verify.yml"], cwd=root,
                env={"PATH": os.environ["PATH"], "HOME": tmp,
                     "ANSIBLE_FILTER_PLUGINS": str(ANSIBLE / "filter_plugins"),
                     "ANSIBLE_BECOME": "false"},
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            calls = (root / "calls").read_text()
            self.assertEqual(calls.count("scancel "), 1)
            self.assertLess(calls.index("MaxSubmitJobs=0"), calls.index("scancel "))
            self.assertLess(calls.index("scancel "), calls.index("MaxSubmitJobs=-1"))
            self.assertEqual((root / "limit").read_text(), "")
