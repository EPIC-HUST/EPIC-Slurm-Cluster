"""Controller registry, migration and incremental deployment contracts."""

import contextlib
import datetime as dt
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import epic_user as cli


class RegistryTests(unittest.TestCase):
    """Exercise the command interface without writing to the live registry."""

    def setUp(self):
        """Build a legacy manifest with exceptions for a disposable registry."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.policy = cli.Policy(cli.ANSIBLE)
        self.ctl = self.policy.controller
        self.a, self.b, self.c = sorted(self.policy.compute)[:3]
        names = sorted(self.policy.protected) + ["alice", "bob"]
        people = [
            dict(name=n, uid=i, gid=i, groups=["EPIC-RL"], slurm_account="epic-rl",
                 shell="/bin/bash", home=f"/home/{n}", ssh_access=[self.b])
            for i, n in enumerate(names, 10000)
        ]
        groups = [dict(name="EPIC-RL", gid=20000), dict(name="CGCL", gid=20001)]
        source = dict(cluster_users=people, access_groups=groups)
        parts = [
            dict(name=self.a, host=self.a, allowed_accounts=["epic-rl"],
                 allowed_users=["bob"], denied_users=["bob"]),
            dict(name=self.b, host=self.b, allowed_accounts=[], allowed_users=[], denied_users=[]),
            dict(name=self.c, host=self.c, allowed_accounts=[],
                 allowed_users=["alice"], denied_users=[]),
        ]
        (self.root / "users.yml").write_text(yaml.safe_dump(source))
        (self.root / "slurm_partitions.yml").write_text(yaml.safe_dump(dict(slurm_partitions=parts)))
        with patch.dict("os.environ", {"SUDO_USER": "administrator"}):
            self.cli("init", str(self.root), "--adopt")

    def cli(self, *words):
        """Use the actual parser and isolated paths."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.run(cli.parser().parse_args(words), self.root, cli.ANSIBLE)
        return out.getvalue()

    def test_migration(self):
        """Preserve explicit grants, denied-user precedence and separate SSH."""
        self.assertEqual(json.loads(self.cli("show", "alice"))["access"],
                         {self.a: ["slurm"], self.b: ["ssh"], self.c: ["slurm"]})
        self.assertEqual(json.loads(self.cli("show", "bob"))["access"], {self.b: ["ssh"]})
        self.assertFalse(json.loads(self.cli("plan"))["slurm"])
        with self.assertRaises(ValueError):
            self.cli("init", str(self.root))

    @patch("epic_user.subprocess.run")
    def test_revision_pin_and_deferred_ssh(self, play):
        """Reject stale review and fetch controller keys on a later SSH-only retry."""
        self.cli("edit", "alice", "--access", self.b + "=none")
        with self.assertRaises(ValueError):
            self.cli("apply", "--revision", "1")
        play.assert_not_called()
        self.cli("apply", "--revision", "2", "--defer", self.b)
        work = json.loads(self.cli("plan"))
        self.assertEqual(work["changes"], {})
        self.assertEqual(work["ssh"], {self.ctl: ["alice"], self.b: ["alice"]})

    @patch("epic_user.today", return_value=dt.date(2028, 2, 28))
    def test_deadline_and_renewal(self, clock):
        """Expiry is exclusive. A valid term extends from its current end."""
        self.assertEqual(json.loads(self.cli("show", "alice"))["status"], "permanent")
        self.cli("add", "visitor", "--uid", "10901", "--account", "nue", "--valid-days", "1")
        row = json.loads(self.cli("show", "visitor"))
        self.assertEqual(row["created_at"], "2028-02-28")
        self.assertEqual(row["expires_at"], "2028-02-29")
        self.assertIn("visitor", self.cli("list", "--expiring", "1"))
        self.cli("renew", "visitor", "--days", "1")
        self.assertNotIn("visitor", self.cli("list", "--expiring", "1"))
        clock.return_value = dt.date(2028, 3, 1)
        self.assertIn("visitor", self.cli("list", "--expired"))
        self.assertNotIn("visitor", self.cli("list", "--expiring", "30"))
        clock.return_value = dt.date(2028, 3, 10)
        self.cli("renew", "visitor", "--days", "1")
        self.assertEqual(json.loads(self.cli("show", "visitor"))["expires_at"], "2028-03-11")
        self.cli("disable", "visitor")
        self.cli("renew", "visitor", "--permanent")
        self.assertEqual(json.loads(self.cli("show", "visitor"))["status"], "disabled")
        self.cli("enable", "visitor")
        self.assertEqual(json.loads(self.cli("show", "visitor"))["status"], "permanent")

    @patch("epic_user.today", return_value=dt.date(2028, 2, 28))
    def test_invalid_validity_does_not_publish(self, clock):
        """Protect administrative identities and reject ambiguous date inputs."""
        before = (self.root / "registry.json").read_bytes()
        for name, option, value in [
            ("alice", "--days", "0"), ("alice", "--expires", ""),
            ("alice", "--expires", "2028-02-28"), ("bob", "--expires", "2028-02-30"),
            ("bob", "--expires", "20280303"),
            (sorted(self.policy.protected)[0], "--days", "90"),
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.cli("renew", name, option, value)
        self.assertEqual(before, (self.root / "registry.json").read_bytes())

    @patch("epic_user.today", return_value=dt.date(2028, 1, 1))
    @patch("epic_user.subprocess.run")
    def test_timer_uses_deployed_snapshot_only(self, play, clock):
        """An unpublished renewal cannot extend real access or ship unrelated changes."""
        self.cli("renew", "alice", "--expires", "2028-01-02")
        self.cli("apply", "--defer", self.a)
        self.cli("renew", "alice", "--days", "30")
        self.cli("edit", "bob", "--groups", "CGCL")
        self.cli("add", "newuser", "--uid", "10901", "--account", "nue")
        self.cli("expire")
        self.assertEqual(play.call_count, 1)
        clock.return_value = dt.date(2028, 1, 2)
        self.cli("expire", "--check")
        self.assertIn("--check", play.call_args.args[0])
        self.assertNotIn("expired_users", json.loads((self.root / "registry.json").read_text()))
        work = json.loads(self.cli("expire"))
        self.assertEqual(work["freeze"], ["alice"])
        self.assertFalse(work["thaw"])
        self.assertEqual(work["changes"], {})
        self.assertEqual(work["identity"][self.ctl], ["alice"])
        self.assertNotIn(self.a, work["identity"])
        self.assertEqual(work["pending"]["ssh"][self.a], ["alice"])
        applied = json.loads((self.root / "applied.json").read_text())
        self.assertEqual(applied["expired_users"], ["alice"])
        deployed = cli.by_name(applied["cluster_users"])
        self.assertNotIn("newuser", deployed)
        self.assertEqual(deployed["bob"]["groups"], ["EPIC-RL"])
        self.cli("expire")
        self.assertEqual(play.call_count, 3)
        self.assertEqual(json.loads(self.cli("plan"))["thaw"], ["alice"])
        self.cli("apply")
        self.assertFalse(json.loads(self.cli("plan"))["slurm"])

    @patch("epic_user.today", return_value=dt.date(2028, 1, 1))
    @patch("epic_user.subprocess.run")
    def test_disabled_deadline_and_scheduler_retry(self, play, clock):
        """Manual disable wins. A timer retries its own work after a failed run."""
        self.cli("disable", "bob")
        for name in ("alice", "bob"):
            self.cli("renew", name, "--days", "2")
        self.cli("apply")
        clock.return_value = dt.date(2028, 1, 3)
        play.side_effect = subprocess.CalledProcessError(2, "ansible-playbook")
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli("expire")
        play.side_effect = None
        work = json.loads(self.cli("expire"))
        self.assertEqual(work["freeze"], ["alice"])
        self.assertNotIn("bob", self.cli("list", "--expired"))
        self.assertFalse((self.root / "expiry-inflight.json").exists())
        self.cli("renew", "bob", "--permanent")
        self.assertEqual(json.loads(self.cli("show", "bob"))["status"], "disabled")

    @patch("epic_user.today", return_value=dt.date(2028, 1, 1))
    @patch("epic_user.subprocess.run")
    def test_expiry_retry_and_reset(self, play, clock):
        """A partial freeze needs retry even if a pending renewal is later applied."""
        self.cli("renew", "alice", "--days", "2")
        self.cli("apply")
        clock.return_value = dt.date(2028, 1, 4)
        play.side_effect = subprocess.CalledProcessError(2, "ansible-playbook")
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli("expire")
        self.assertTrue((self.root / "expiry-inflight.json").exists())
        self.assertEqual(json.loads(self.cli("plan"))["freeze"], ["alice"])
        self.cli("renew", "alice", "--permanent")
        work = json.loads(self.cli("plan"))
        self.assertEqual(work["thaw"], ["alice"])
        self.assertEqual(work["clear_dates"], ["alice"])
        play.side_effect = None
        self.cli("apply", "--defer", self.a)
        self.assertEqual(json.loads(self.cli("plan"))["clear_dates"], ["alice"])
        self.assertFalse((self.root / "expiry-inflight.json").exists())

    def test_scoped_edits(self):
        """Change a single SSH target without requesting the Slurm role."""
        self.cli("edit", "alice", "--access", self.b + "=none")
        work = json.loads(self.cli("plan"))
        self.assertEqual(work["ssh"], {self.ctl: ["alice"], self.b: ["alice"]})
        self.assertFalse(work["slurm"] or work["identity"] or work["quota"])
        self.cli("edit", "alice", "--access", self.b + "=ssh,slurm")
        work = json.loads(self.cli("plan"))
        self.assertTrue(work["slurm"])
        self.assertFalse(work["ssh"] or work["identity"])
        self.assertIn("alice", self.cli("list", "--right", "slurm", "--host", self.b))
        self.assertNotIn("bob", self.cli("list", "--right", "slurm", "--host", self.b))

    @patch("epic_user.verify_local_user")
    @patch("epic_user.sys.stdin.isatty", return_value=True)
    @patch("epic_user.subprocess.run")
    def test_ood_password_is_interactive_and_scoped(self, process, terminal, verify):
        """Pass only validated names to the fixed password editor under the registry lock."""
        self.cli("ood-passwd", "alice")
        self.assertEqual(process.call_args.args[0], [
            "/usr/bin/htpasswd", "-B", "-C", "10", "/etc/ood/auth/htpasswd", "alice",
        ])
        self.assertNotIn("input", process.call_args.kwargs)
        self.assertEqual(json.loads(self.cli("history", "--last", "1"))["action"], "ood-passwd")
        terminal.return_value = False
        with self.assertRaises(ValueError):
            self.cli("ood-passwd", "alice")
        terminal.return_value = True
        self.cli("add", "newuser", "--uid", "10999", "--account", "epic-rl")
        self.cli("disable", "bob")
        for name in sorted(self.policy.protected) + ["bob", "newuser", "unknown", "root", "administrator"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.cli("ood-passwd", name)
        process.assert_called_once()

    @patch("epic_user.today", return_value=dt.date(2028, 1, 1))
    @patch("epic_user.subprocess.run")
    def test_ood_password_requires_deployed_renewal(self, process, clock):
        """A draft renewal must not undo a deployed suspension or expired login."""
        self.cli("renew", "alice", "--days", "1")
        self.cli("disable", "bob")
        self.cli("apply")
        clock.return_value = dt.date(2028, 1, 2)
        self.cli("renew", "alice", "--permanent")
        self.cli("enable", "bob")
        process.reset_mock()
        for name in ("alice", "bob"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.cli("ood-passwd", name)
        process.assert_not_called()

    @patch("epic_user.subprocess.run")
    def test_live_admin_group_blocks_password_reset(self, process):
        """A stale deployment of either administrator group must fail closed."""
        from types import SimpleNamespace

        alice = json.loads(self.cli("show", "alice"))
        entry = SimpleNamespace(pw_name="alice", pw_uid=alice["uid"], pw_gid=alice["gid"],
                                pw_shell=alice["shell"])
        with patch("pwd.getpwnam", return_value=entry), patch("os.getgrouplist", return_value=[42]):
            for group in ("epic-operators", "epic-superadmins", "sudo"):
                with patch("grp.getgrgid", return_value=SimpleNamespace(gr_name=group)):
                    with self.assertRaisesRegex(ValueError, "privileged"):
                        self.cli("ood-passwd", "alice")
        process.assert_not_called()

    def test_operator_sudoers_has_one_command(self):
        """The CLI is the sole operator entry point, even during migration."""
        path = cli.ANSIBLE / "roles/cluster_operator/templates/epic-operators.sudoers.j2"
        rules = [line for line in path.read_text().splitlines() if line and not line.startswith("#")]
        self.assertEqual(rules, [
            "Defaults:%epic-operators !setenv",
            "Cmnd_Alias EPIC_USERS = /usr/local/sbin/epic-user",
            "%epic-operators ALL=(root) NOPASSWD: EPIC_USERS",
            "%epic-superadmins ALL=(ALL:ALL) ALL",
        ])

    def test_operator_cannot_edit_admin(self):
        with patch.dict("os.environ", {"SUDO_USER": "operator"}):
            with self.assertRaises(ValueError):
                self.cli("edit", sorted(self.policy.protected)[0], "--groups", "CGCL")

    def test_invalid_edits_are_atomic(self):
        """Prevent ambiguous UIDs, administrator changes and invalid selections."""
        before = (self.root / "registry.json").read_bytes()
        for args in [
            ("edit", "alice", "--groups", "sudo"),
            ("edit", "bob", "--access", "unknown=ssh"),
            ("edit", "alice", "--access", self.a + "=root"),
            ("edit", "alice", "--account", "invalid"),
            ("add", "other", "--account", "epic-rl", "--uid", "10000"),
            ("disable", sorted(self.policy.protected)[0]),
            ("plan", "--defer", self.ctl),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.cli(*args)
        self.assertEqual(before, (self.root / "registry.json").read_bytes())

    @patch("epic_user.subprocess.run")
    def test_new_account_and_deferred_host(self, play):
        """A successful partial run must leave work queued on the offline host."""
        self.cli("add", "newuser", "--account", "epic-rl", "--uid", "10999",
                 "--groups", "EPIC-RL,CGCL", "--access", self.b + "=slurm")
        work = json.loads(self.cli("plan", "--defer", self.a))
        self.assertEqual(work["identity"][self.b], ["newuser"])
        self.assertEqual(work["ssh"], {self.ctl: ["newuser"]})
        self.assertNotIn(self.a, work["identity"])
        self.cli("check", "--defer", self.a)
        self.assertIn("--check", play.call_args.args[0])
        self.assertEqual(json.loads(self.cli("plan", "--defer", self.a)), work)
        self.cli("apply", "--defer", self.a)
        pending = json.loads(self.cli("plan"))
        self.assertEqual(pending["identity"], {self.a: ["newuser"]})
        self.assertFalse(pending["slurm"])
        self.cli("apply")
        self.cli("apply")
        self.assertEqual(play.call_count, 3)
        self.assertIn("newuser", self.cli("history"))
        self.assertTrue(json.loads(self.cli("plan", "--full"))["slurm"])

    @patch("epic_user.subprocess.run")
    def test_failed_retry_after_revert(self, play):
        """An unsuccessful apply may have already modified some nodes."""
        self.cli("disable", "alice")
        play.side_effect = subprocess.CalledProcessError(2, "ansible-playbook")
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli("apply")
        self.assertEqual(json.loads((self.root / "applied.json").read_text())["revision"], 1)
        self.cli("enable", "alice")
        work = json.loads(self.cli("plan"))
        self.assertTrue(work["slurm"])
        self.assertEqual(work["identity"][self.a], ["alice"])
        play.side_effect = None
        self.cli("apply")
        self.assertFalse(json.loads(self.cli("plan"))["identity"])
