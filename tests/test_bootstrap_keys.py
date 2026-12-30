"""Exercise the administrator grant migration independently of a live SSH server."""

import base64
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ansible" / "filter_plugins"))
from bootstrap_keys import BEGIN, END, epic_bootstrap_keys


def public(byte, comment):
    wire = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + byte * 32
    return f"ssh-ed25519 {base64.b64encode(wire).decode()} {comment}"


HOST = "epic-cluster-controller-01"
KEY = public(b"c", "administrator@" + HOST)
RDM = public(b"r", "Loren@RDM")
PC = public(b"p", "loren@Loren_R16")
BLOCK = f"{BEGIN}\n{KEY}\n{END}\n"


def render(text):
    return epic_bootstrap_keys(text, KEY, HOST)


class BootstrapKeysTests(unittest.TestCase):
    def test_empty_and_existing_unrelated_grants(self):
        self.assertEqual(render(""), BLOCK)
        old = f"# personal\n{RDM}\n{PC}"
        self.assertEqual(render(old), old + "\n" + BLOCK)

    def test_adoption_and_repeated_runs_preserve_every_other_line(self):
        before = f"# Maintainers\r\n\r\n{RDM}  \r\n{PC}\n# Cluster hosts\n"
        after = f'\nfrom="192.0.2.1" {public(b"x", "unrelated")}\n# last'
        old = before + public(b"c", "old comment") + "\n" + after
        new = before + BLOCK + after
        self.assertEqual(render(old), new)
        self.assertEqual(render(new), new)

    def test_fail_closed_on_ambiguous_grants(self):
        for old in (BEGIN, END, BLOCK * 2, BLOCK + KEY, f"{KEY}\n{KEY}",
                    f"{BEGIN}\n{KEY}\n{BEGIN}", f"{BEGIN}\n{RDM}\n{END}",
                    f"{BEGIN}\n{KEY}\n{PC}\n{END}", f'restrict {KEY}',
                    f'{END}\n{KEY}\n{BEGIN}', f'from="192.0.2.1" {KEY}'):
            with self.subTest(old=old), self.assertRaises(ValueError):
                render(old)

    def test_no_unplanned_rotation_or_extra_key_from_controller(self):
        for source in ("", "ssh-ed25519 AAAA", KEY + "\n" + PC, RDM):
            with self.subTest(source=source), self.assertRaises(ValueError):
                epic_bootstrap_keys(BLOCK, source, HOST)
