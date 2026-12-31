"""Controller registry, migration and incremental deployment contracts."""

import contextlib
import datetime as dt
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import epic_user as cli
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/epic_users"))
import passenger_wsgi as ui


class RegistryPermissionTests(unittest.TestCase):
    """Check actual filesystem ACLs on a provisioned controller without using live files."""

    @unittest.skipUnless(Path("/usr/bin/setfacl").exists() and Path("/usr/bin/getfacl").exists(),
                         "requires POSIX ACL tools")
    def test_reader_acls_survive_atomic_replacement(self):
        """Both named groups retain read access under the service umask."""
        import grp

        groups = ("epic-operators", "epic-superadmins")
        for group in groups:
            try:
                grp.getgrnam(group)
            except KeyError:
                self.skipTest(f"requires {group}")
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cli.reader_acl(root, check=True)
            self.assertEqual(root.stat().st_mode & 0o777, 0o700)
            cli.reader_acl(root)
            archive = cli.snapshot_dir(root)
            registry = root / "registry.yml"
            cli.write_yaml(registry, {"revision": 1})
            cli.write_yaml(registry, {"revision": 2})
            cli.audit(root, "test")
            for path in (root, archive, registry, root / "history.jsonl"):
                rights = "r-x" if path.is_dir() else "r--"
                self.assertEqual(path.stat().st_mode & 0o777, 0o750 if path.is_dir() else 0o640)
                acl = subprocess.check_output(["/usr/bin/getfacl", "-cp", str(path)], text=True)
                for group in groups:
                    self.assertIn(f"group:{group}:{rights}", acl.splitlines())
                self.assertIn("other::---", acl.splitlines())
            cli.write_yaml(root / "request.yml", {}, private=True)
            self.assertEqual((root / "request.yml").stat().st_mode & 0o777, 0o600)


class RegistryTests(unittest.TestCase):
    """Exercise the command interface without writing to the live registry."""

    def setUp(self):
        """Build a legacy manifest with exceptions for a disposable registry."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "registry"
        self.root.mkdir()
        # Permission integration is checked separately on a controller with POSIX ACLs.
        acl = patch("epic_user.reader_acl")
        self.reader_acl = acl.start()
        self.addCleanup(acl.stop)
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
        # Migration needs the complete inventory, including newly added nodes.
        parts = {
            host: dict(name=name, host=host, allowed_accounts=[], allowed_users=[], denied_users=[])
            for host, name in self.policy.partitions.items()
        }
        parts[self.a].update(allowed_accounts=["epic-rl"], allowed_users=["bob"], denied_users=["bob"])
        parts[self.c].update(allowed_users=["alice"])
        (self.root / "users.yml").write_text(yaml.safe_dump(source))
        (self.root / "slurm_partitions.yml").write_text(
            yaml.safe_dump(dict(slurm_partitions=list(parts.values())))
        )
        with patch.dict("os.environ", {"SUDO_USER": "administrator"}):
            self.cli("init", str(self.root), "--adopt")

    def cli(self, *words):
        """Use the actual parser and isolated paths."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.run(cli.parser().parse_args(words), self.root, cli.ANSIBLE)
        return out.getvalue()

    def test_help_for_all_commands(self):
        """Every command identifies the actor, options and an invocation."""
        top = cli.parser().format_help()
        self.assertIn("常用流程", top)
        for command in ("init", "migrate", "list", "show", "history", "validate", "ood-passwd",
                        "add", "edit", "disable", "enable", "renew", "expire", "plan", "check", "apply", "web-deploy"):
            with self.subTest(command=command):
                self.assertIn(command, top)
                output = io.StringIO()
                with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as stop:
                    cli.parser().parse_args([command, "--help"])
                self.assertEqual(stop.exception.code, 0)
                self.assertIn("sudo epic-user " + command, output.getvalue())
                role = "仅超级管理员" if command in ("init", "migrate") else "业务管理员和超级管理员"
                self.assertIn(role, output.getvalue())
                self.assertIn("--help", output.getvalue())

    def test_superadmin_init_and_registry_migration(self):
        """Both bootstrap and later format conversions accept named superadmins."""
        with patch.dict("os.environ", {"SUDO_USER": sorted(self.policy.superadmins - {"administrator", "root"})[0]}):
            with contextlib.redirect_stdout(io.StringIO()):
                cli.run(cli.parser().parse_args(["init", str(self.root)]),
                        self.root.parent / "fresh", cli.ANSIBLE)
            self.cli("migrate", "--check")
        with patch.dict("os.environ", {"SUDO_USER": sorted(self.policy.protected - self.policy.superadmins)[0]}):
            for command in (["init", str(self.root)], ["migrate"]):
                with self.assertRaisesRegex(ValueError, "superadministrator"):
                    self.cli(*command)

    def make_json_registry(self):
        """Build a previous-release directory with drafts, retries and multiple snapshots."""
        self.cli("renew", "alice", "--expires", "2099-07-01")
        files = {path.relative_to(self.root): cli.read_yaml(path)
                 for path in cli.registry_paths(self.root, "yml")}
        files[Path("inflight.yml")] = {"identity": {self.b: ["bob"]}, "full": False}
        files[Path("expiry-inflight.yml")] = {"freeze": ["alice"]}
        files[Path("snapshots/2-expiry-2026-12-01.yml")] = files[Path("registry.yml")]
        for name, data in files.items():
            (self.root / name).with_suffix(".json").write_text(json.dumps(data))
            (self.root / name).unlink(missing_ok=True)
        return files

    def test_json_upgrade_preserves_snapshots_and_retries(self):
        """Dry runs do not publish anything. Conversion is repeatable after a partial copy."""
        original = self.make_json_registry()
        history = self.root / "history.jsonl"
        audit = history.read_bytes()
        with self.assertRaisesRegex(ValueError, "migrate"):
            self.cli("init", str(self.root))
        self.cli("migrate", "--check")
        self.assertEqual(cli.registry_paths(self.root, "yml"), [])
        self.assertEqual(history.read_bytes(), audit)
        cli.write_yaml(self.root / "registry.yml", original[Path("registry.yml")])
        self.cli("migrate")
        for name, data in original.items():
            self.assertEqual(cli.read_yaml(self.root / name), data)
            backup = self.root.parent / "registry-json-backup" / name.with_suffix(".json")
            self.assertEqual(json.loads(backup.read_text()), data)
        self.assertEqual(cli.registry_paths(self.root, "json"), [])
        self.assertTrue(history.read_bytes().startswith(audit))
        self.assertEqual(json.loads(self.cli("show", "alice"))["expires_at"], "2099-07-01")
        self.assertEqual(self.cli("migrate").count("Archived"), 0)
        self.assertEqual(cli.read_yaml(self.root / "applied.yml")["revision"], 1)

    def test_conflicting_copy_rejected_before_archival(self):
        """Do not overwrite diverging files or continue with an ambiguous baseline."""
        original = self.make_json_registry()
        cli.write_yaml(self.root / "registry.yml", original[Path("applied.yml")])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.cli("migrate")
        self.assertFalse((self.root.parent / "registry-json-backup").exists())
        self.assertEqual(len(cli.registry_paths(self.root, "json")), len(original))
        with self.assertRaisesRegex(ValueError, "migrate"):
            self.cli("apply")

    def test_failed_acl_keeps_last_published_inode(self):
        """Failure to grant read access cannot publish a partially prepared file."""
        path = self.root / "registry.yml"
        original = path.read_bytes()
        self.reader_acl.side_effect = OSError("ACL setup failed")
        with self.assertRaises(OSError):
            self.cli("edit", "alice", "--groups", "CGCL")
        self.assertEqual(path.read_bytes(), original)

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
        """A deferred revocation needs no public key, controller SSH or Remote Files work."""
        self.cli("edit", "alice", "--access", self.b + "=none")
        with self.assertRaises(ValueError):
            self.cli("apply", "--revision", "1")
        play.assert_not_called()
        self.cli("apply", "--revision", "2", "--defer", self.b)
        work = json.loads(self.cli("plan"))
        self.assertEqual(work["changes"], {})
        self.assertEqual(work["ssh"], {})
        self.assertEqual(work["pending"]["ssh"], {self.b: ["alice"]})
        work = json.loads(self.cli("plan", "--resume", self.b))
        self.assertEqual(work["ssh"], {self.b: ["alice"]})
        self.assertEqual(work["ssh_key_source_users"], [])
        self.assertEqual(work["ood_remote_users"], [])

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
        before = (self.root / "registry.yml").read_bytes()
        for name, option, value in [
            ("alice", "--days", "0"), ("alice", "--expires", ""),
            ("alice", "--expires", "2028-02-28"), ("bob", "--expires", "2028-02-30"),
            ("bob", "--expires", "20280303"),
            (sorted(self.policy.protected)[0], "--days", "90"),
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.cli("renew", name, option, value)
        self.assertEqual(before, (self.root / "registry.yml").read_bytes())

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
        self.assertNotIn("expired_users", cli.read_yaml(self.root / "registry.yml"))
        work = json.loads(self.cli("expire"))
        self.assertEqual(work["freeze"], ["alice"])
        self.assertFalse(work["thaw"])
        self.assertEqual(work["changes"], {})
        self.assertEqual(work["identity"][self.ctl], ["alice"])
        self.assertNotIn(self.a, work["identity"])
        self.assertEqual(work["pending"]["ssh"][self.a], ["alice"])
        applied = cli.read_yaml(self.root / "applied.yml")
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
        self.assertFalse((self.root / "expiry-inflight.yml").exists())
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
        self.assertTrue((self.root / "expiry-inflight.yml").exists())
        self.assertEqual(json.loads(self.cli("plan"))["freeze"], ["alice"])
        self.cli("renew", "alice", "--permanent")
        work = json.loads(self.cli("plan"))
        self.assertEqual(work["thaw"], ["alice"])
        self.assertEqual(work["clear_dates"], ["alice"])
        play.side_effect = None
        self.cli("apply", "--defer", self.a)
        self.assertEqual(json.loads(self.cli("plan"))["clear_dates"], ["alice"])
        self.assertFalse((self.root / "expiry-inflight.yml").exists())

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
        edits = ", ".join("/usr/local/sbin/epic-user " + action + " --revision *"
                          for action in ("add", "edit", "renew", "disable", "enable"))
        self.assertEqual(rules, [
            "Defaults:%epic-operators !setenv",
            "Cmnd_Alias EPIC_USERS = /usr/local/sbin/epic-user",
            "%epic-operators ALL=(root) NOPASSWD: EPIC_USERS",
            "%epic-superadmins ALL=(ALL:ALL) ALL",
            "Cmnd_Alias EPIC_USER_EDITS = " + edits,
            "%epic-superadmins ALL=(root) NOPASSWD: EPIC_USER_EDITS",
            "%epic-superadmins ALL=(root) NOPASSWD: /usr/local/sbin/epic-user web-deploy *",
        ])

    @patch("epic_user.subprocess.run")
    def test_incremental_web_deployment(self, process):
        """A reviewed check survives closing the browser but cannot authorize a different plan."""
        actor, other = sorted(self.policy.protected)[:2]
        self.cli("edit", "alice", "--groups", "CGCL")
        body = dict(revision=2, defer=[self.b], stage="plan", plan_id=None)

        def request(stage):
            return ui.deployment_command(dict(body, stage=stage), self.policy)

        def worker(job):
            cmd = process.call_args.args[0]
            self.assertEqual(cmd[0], "/usr/bin/systemd-run")
            self.assertIn("--setenv=SUDO_USER=" + actor, cmd)
            self.assertIn("--setenv=EPIC_USER_JOB=" + job["id"], cmd)
            with patch.dict(os.environ, {"EPIC_USER_JOB": job["id"]}):
                self.cli(*cmd[cmd.index("/usr/local/sbin/epic-user") + 1:])
            self.assertEqual(process.call_args.args[0][0], "/usr/bin/ansible-playbook")

        with patch.dict(os.environ, {"SUDO_USER": actor}):
            preview = json.loads(self.cli(*request("plan")))
            self.assertTrue(preview["runnable"])
            self.assertEqual(preview["pending"]["identity"][self.b], ["alice"])
            body["plan_id"] = preview["plan_id"]
            with self.assertRaisesRegex(ValueError, "check required"):
                self.cli(*request("apply"))
            worker(json.loads(self.cli(*request("check"))))
            self.assertIn("--check", process.call_args.args[0])
            self.assertEqual(cli.read_yaml(self.root / "applied.yml")["revision"], 1)
            with patch.dict(os.environ, {"SUDO_USER": other}):
                with self.assertRaisesRegex(ValueError, "check required"):
                    self.cli(*request("apply"))
            body["defer"] = []
            with self.assertRaisesRegex(ValueError, "plan changed"):
                self.cli(*request("apply"))
            body["defer"] = [self.b]
            worker(json.loads(self.cli(*request("apply"))))
            self.assertNotIn("--check", process.call_args.args[0])
            self.assertEqual(cli.web_job(self.root)["status"], "success")
            self.assertEqual(cli.read_yaml(self.root / "applied.yml")["revision"], 2)
            with self.assertRaisesRegex(ValueError, "plan changed"):
                self.cli(*request("apply"))

    @patch("epic_user.subprocess.run")
    def test_web_job_rejects_stale_and_failed_checks(self, process):
        """Reject a registry edit made between queueing a task and starting its worker."""
        actor = sorted(self.policy.protected)[0]
        self.cli("disable", "alice")
        with patch.dict(os.environ, {"SUDO_USER": actor}):
            preview = json.loads(self.cli("web-deploy", "plan", "--revision", "2"))
            args = ["web-deploy", "check", "--revision", "2", "--plan-id", preview["plan_id"]]
            job = json.loads(self.cli(*args))
            self.cli("enable", "alice")
            with patch.dict(os.environ, {"EPIC_USER_JOB": job["id"]}):
                with self.assertRaisesRegex(ValueError, "revision changed"):
                    self.cli(*args)
            self.assertEqual(cli.web_job(self.root)["status"], "failed")
            self.assertEqual(process.call_count, 1)

    @patch("epic_user.subprocess.run")
    def test_web_check_failure_blocks_apply(self, process):
        """Do not allow a failed check or an unavailable status query to authorize deployment."""
        actor = sorted(self.policy.protected)[0]
        self.cli("disable", "alice")
        with patch.dict(os.environ, {"SUDO_USER": actor}):
            preview = json.loads(self.cli("web-deploy", "plan", "--revision", "2"))
            scope = ["--revision", "2", "--plan-id", preview["plan_id"]]
            job = json.loads(self.cli("web-deploy", "check", *scope))
            process.side_effect = subprocess.TimeoutExpired("systemctl", 5)
            with self.assertRaisesRegex(ValueError, "registry busy"):
                self.cli("web-deploy", "apply", *scope)
            process.side_effect = subprocess.CalledProcessError(2, "ansible-playbook")
            with patch.dict(os.environ, {"EPIC_USER_JOB": job["id"]}):
                with self.assertRaises(subprocess.CalledProcessError):
                    self.cli("web-deploy", "check", *scope)
            self.assertEqual(cli.web_job(self.root)["status"], "failed")
            with self.assertRaisesRegex(ValueError, "check required"):
                self.cli("web-deploy", "apply", *scope)
            self.assertEqual(cli.read_yaml(self.root / "applied.yml")["revision"], 1)

    def test_web_rejects_initial_full_sync(self):
        """An uninitialized baseline requires the terminal even for an administrator."""
        (self.root / "applied.yml").unlink()
        with patch.dict(os.environ, {"SUDO_USER": sorted(self.policy.protected)[0]}):
            with self.assertRaisesRegex(ValueError, "full deployment"):
                self.cli("web-deploy", "plan", "--revision", "1")

    def test_deployment_api_rejects_arbitrary_parameters(self):
        """The web endpoint must not expose a CLI or administrative actions."""
        body = dict(stage="plan", revision=1, defer=[], plan_id=None)
        for extra in (dict(stage="init"), dict(stage="expire"), dict(stage="migrate"),
                      dict(stage="apply", plan_id="no"), dict(actor="root"), dict(full=True),
                      dict(defer=[self.ctl]), dict(defer=["--full"]), dict(revision=True)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                ui.deployment_command(dict(body, **extra), self.policy)

    def web_access(self):
        """Submit one selection per node, even for nodes without a grant."""
        access = {host: [] for host in self.policy.compute}
        access[self.a] = ["ssh"]
        access[self.b] = ["slurm"]
        return access

    def test_web_edits_pin_the_revision_inside_the_lock(self):
        """A competing edit must not be overwritten even after the web preflight."""
        data = cli.read_yaml(self.root / "registry.yml")
        access = self.web_access()
        body = dict(action="add", name="visitor", uid=10999, account="epic-rl",
                    groups=["EPIC-RL", "CGCL"], validity=90, access=access, revision=1)
        self.cli(*ui.command(body, self.policy, data, actor="operator"))
        created = json.loads(self.cli("show", "visitor"))
        self.assertEqual(created["groups"], body["groups"])
        self.assertEqual(created["access"], {self.a: ["ssh"], self.b: ["slurm"]})
        self.assertIsNotNone(created["expires_at"])
        for action in ("edit", "renew", "disable", "enable"):
            args = dict(action=action, name="alice", revision=1)
            if action == "edit":
                args.update(groups=[], account="cgcl", access=access)
            if action == "renew":
                args.update(validity="permanent")
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, "revision changed"):
                self.cli(*ui.command(args, self.policy, data, actor="operator"))
        overview = ui.overview(self.root, self.policy, "operator", "epic-operators")
        self.assertEqual((overview["revision"], overview["applied"]), (2, 1))
        self.assertEqual(list(overview["changes"]), ["visitor"])
        self.assertEqual(overview["history"][0]["action"], "add")

    def test_admin_resource_edits_keep_roles_in_configuration(self):
        """Only superadmins may edit resources for either administrator role."""
        superadmin = sorted(self.policy.protected & self.policy.superadmins)[0]
        operator = sorted(self.policy.protected - self.policy.superadmins)[0]
        for actor in (superadmin, operator):
            view = ui.overview(self.root, self.policy, actor, self.policy.role(actor))
            users = cli.by_name(view["users"])
            self.assertEqual(users[superadmin]["role"], "epic-superadmins")
            self.assertEqual(users[operator]["role"], "epic-operators")
            self.assertEqual(users["alice"]["role"], "user")
            self.assertTrue(users["alice"]["can_edit"])
            for target in (operator, superadmin):
                self.assertEqual(users[target]["can_edit"], actor == superadmin)

        for target in (operator, superadmin):
            data = cli.read_yaml(self.root / "registry.yml")
            body = dict(action="edit", name=target, revision=data["revision"], account="cgcl",
                        groups=["CGCL"], access=self.web_access())
            with self.assertRaises(ValueError):
                ui.command(body, self.policy, data, actor=operator)
            for change in (dict(body, role="user"), dict(body, groups=["epic-superadmins"]),
                           dict(action="disable"), dict(action="enable"),
                           dict(action="renew", validity=90)):
                request = dict(change, name=target, revision=data["revision"])
                with self.subTest(change=change), self.assertRaises(ValueError):
                    ui.command(request, self.policy, data, actor=superadmin)
            args = ui.command(body, self.policy, data, actor=superadmin)
            with patch.dict("os.environ", {"SUDO_USER": operator}):
                with self.assertRaisesRegex(ValueError, "protected"):
                    self.cli(*args)
            with patch.dict("os.environ", {"SUDO_USER": superadmin}):
                self.cli(*args)
                with self.assertRaisesRegex(ValueError, "revision changed"):
                    self.cli(*args)
                with self.assertRaisesRegex(ValueError, "protected"):
                    self.cli("disable", target)
            record = cli.by_name(cli.read_yaml(self.root / "registry.yml")["cluster_users"])[target]
            self.assertEqual(record["groups"], ["CGCL"])
            self.assertEqual(record["slurm_account"], "cgcl")
            self.assertEqual(record["access"], {self.a: ["ssh"], self.b: ["slurm"]})
            self.assertNotIn("role", record)
            self.assertIsNone(record["expires_at"])
            self.assertFalse(record["disabled"])
            self.assertEqual(json.loads(self.cli("history", "--last", "1"))["actor"], superadmin)

    def test_admin_groups_are_not_assignable_resources(self):
        """Reject accidental use of system administrator groups in the registry."""
        for group in ("epic-operators", "epic-superadmins"):
            data = cli.read_yaml(self.root / "registry.yml")
            data["access_groups"].append(dict(name=group, gid=20002))
            with self.assertRaisesRegex(ValueError, "administrators.yml"):
                self.policy.validate(data)

    @patch("passenger_wsgi.subprocess.run")
    def test_operator_web_save_is_limited_to_ordinary_users_and_same_origin(self, process):
        """No deployment, raw arguments, operator edits of admins or cross-origin writes."""
        def send(body, site="same-origin"):
            raw = json.dumps(body).encode()
            env = {"wsgi.input": io.BytesIO(raw), "HTTP_X_EPIC_USER": "registry",
                   "HTTP_SEC_FETCH_SITE": site, "CONTENT_TYPE": "application/json",
                   "CONTENT_LENGTH": str(len(raw))}
            with patch.object(cli, "REGISTRY", self.root):
                return ui.save(env, self.policy, "operator")

        body = dict(action="disable", name="alice", revision=1)
        with self.assertRaises(PermissionError):
            send(body, "cross-site")
        for override in (dict(name=sorted(self.policy.protected)[0]), dict(name="--help"),
                         dict(action="apply"), dict(action="ood-passwd"), dict(argv=["--full"])):
            with self.subTest(override=override), self.assertRaises(ValueError):
                send({**body, **override})
        self.assertEqual(send(dict(body, revision=0))[0], "409 Conflict")
        process.assert_not_called()
        process.return_value.returncode = 0
        self.assertEqual(send(body)[0], "200 OK")
        self.assertEqual(process.call_args.args[0], [
            "/usr/bin/sudo", "-n", "--", "/usr/local/sbin/epic-user",
            "disable", "--revision", "1", "alice",
        ])

    @patch("passenger_wsgi.administrator", side_effect=PermissionError)
    def test_ood_denies_unprivileged_requests(self, actor):
        """Spoofing a header must not bypass the PUN identity check."""
        for method, query in (("GET", ""), ("GET", "state"), ("POST", "save"),
                              ("GET", "job"), ("POST", "deploy")):
            status = []
            ui.application({"REQUEST_METHOD": method, "QUERY_STRING": query,
                            "REMOTE_USER": "administrator"},
                           lambda code, headers: status.append(code))
            self.assertEqual(status, ["403 Forbidden"])

    def test_operator_cannot_edit_admin(self):
        with patch.dict("os.environ", {"SUDO_USER": "operator"}):
            with self.assertRaises(ValueError):
                self.cli("edit", sorted(self.policy.protected)[0], "--groups", "CGCL")

    def test_invalid_edits_are_atomic(self):
        """Prevent ambiguous UIDs, administrator changes and invalid selections."""
        before = (self.root / "registry.yml").read_bytes()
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
        self.assertEqual(before, (self.root / "registry.yml").read_bytes())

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
        self.assertEqual(pending["pending"]["identity"], {self.a: ["newuser"]})
        self.assertFalse(pending["slurm"])
        self.cli("apply")
        self.assertEqual(play.call_count, 2)
        self.cli("apply", "--resume", self.a)
        self.assertEqual(play.call_count, 3)
        self.assertIn("newuser", self.cli("history"))
        self.assertTrue(json.loads(self.cli("plan", "--full"))["slurm"])

    @patch("epic_user.subprocess.run")
    def test_offline_catchup_and_failed_resume(self, play):
        """Simulate the old pending format plus an interrupted compute-only catch-up."""
        baseline = cli.read_yaml(self.root / "applied.yml")
        names = sorted(cli.by_name(baseline["cluster_users"]))
        baseline["pending"] = {"ssh": {self.b: names}, "identity": {}, "quota": {}}
        cli.write_yaml(self.root / "applied.yml", baseline)
        self.assertEqual(ui.overview(self.root, self.policy, "admin", "role")["deferred"], [self.b])
        self.cli("edit", "alice", "--access", self.a + "=ssh")
        work = json.loads(self.cli("apply"))
        self.assertEqual(work["ssh"], {self.ctl: ["alice"], self.a: ["alice"]})
        self.assertEqual(work["ood_remote_users"], ["alice"])
        self.assertEqual(work["pending"]["ssh"][self.b], names)
        self.assertNotIn(self.b, json.loads(self.cli("plan", "--full"))["ssh"])
        work = json.loads(self.cli("check", "--resume", self.b))
        self.assertEqual(work["ssh"], {self.b: names})
        self.assertEqual(work["ssh_key_source_users"], names)
        self.assertEqual(work["ood_remote_users"], [])
        play.side_effect = subprocess.CalledProcessError(4, "ansible-playbook")
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli("apply", "--resume", self.b)
        retry = json.loads(self.cli("plan"))
        self.assertEqual(retry["deferred_hosts"], [self.b])
        self.assertFalse(retry["ssh"] or retry["ood_remote_users"] or retry["ssh_key_source_users"])
        play.side_effect = None
        self.cli("apply", "--resume", self.b)
        self.assertFalse(json.loads(self.cli("plan"))["deferred_hosts"])

    @patch("epic_user.subprocess.run")
    def test_failed_defer_then_failed_resume_still_holds_host(self, play):
        """Both operations may fail before the hold has ever reached applied.yml."""
        self.cli("disable", "alice")
        play.side_effect = subprocess.CalledProcessError(4, "ansible-playbook")
        for flag in ("--defer", "--resume"):
            with self.assertRaises(subprocess.CalledProcessError):
                self.cli("apply", flag, self.a)
            work = json.loads(self.cli("plan"))
            self.assertEqual(work["deferred_hosts"], [self.a])
            self.assertNotIn(self.a, work["ssh"])
            self.assertIn("alice", work["pending"]["ssh"][self.a])
        play.side_effect = None
        self.cli("apply", "--resume", self.a)
        self.assertEqual(json.loads(self.cli("plan"))["deferred_hosts"], [])

    @patch("epic_user.subprocess.run")
    def test_hold_without_tasks_and_web_resume(self, play):
        """Empty holds survive refresh and a web check must bind its resume choice."""
        self.cli("apply", "--defer", self.a)
        play.assert_not_called()
        self.assertEqual(json.loads(self.cli("plan"))["deferred_hosts"], [self.a])
        with self.assertRaisesRegex(ValueError, "cannot defer"):
            self.cli("plan", "--defer", self.a, "--resume", self.a)
        with self.assertRaisesRegex(ValueError, "not deferred"):
            self.cli("plan", "--resume", self.b)
        body = dict(stage="plan", revision=1, defer=[], resume=[self.a], plan_id=None)
        with patch.dict(os.environ, {"SUDO_USER": sorted(self.policy.protected)[0]}):
            result = json.loads(self.cli(*ui.deployment_command(body, self.policy)))
            self.assertTrue(result["runnable"])
            self.assertEqual(result["deferred_hosts"], [])
            body.update(stage="check", plan_id=result["plan_id"])
            self.cli(*ui.deployment_command(body, self.policy))
            self.assertEqual(play.call_args.args[0][-2:], ["--resume", self.a])
        for bad in ([self.ctl], [self.a, self.a], ["--full"], True):
            with self.assertRaises(ValueError):
                ui.deployment_command(dict(body, resume=bad), self.policy)

    @patch("epic_user.subprocess.run")
    def test_failed_retry_after_revert(self, play):
        """An unsuccessful apply may have already modified some nodes."""
        self.cli("disable", "alice")
        play.side_effect = subprocess.CalledProcessError(2, "ansible-playbook")
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli("apply")
        self.assertEqual(cli.read_yaml(self.root / "applied.yml")["revision"], 1)
        self.cli("enable", "alice")
        work = json.loads(self.cli("plan"))
        self.assertTrue(work["slurm"])
        self.assertEqual(work["identity"][self.a], ["alice"])
        play.side_effect = None
        self.cli("apply")
        self.assertFalse(json.loads(self.cli("plan"))["identity"])
