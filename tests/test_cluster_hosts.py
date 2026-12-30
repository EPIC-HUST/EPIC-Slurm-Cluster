"""Exercise the same hosts renderer used by Ansible in check and apply mode."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ansible" / "filter_plugins"))
from cluster_hosts import BEGIN, END, epic_cluster_hosts


CONTROLLER = "epic-cluster-controller-01"
A100 = "epic-cluster-compute-a100-01"
HOSTS = {CONTROLLER: "192.168.77.251", A100: "192.168.77.10"}


class ClusterHostsTests(unittest.TestCase):
    def test_migrate_loopback_and_old_addresses_once(self):
        original = (
            f"127.0.0.1 localhost\n127.0.0.1 {A100}\n"
            f"222.20.99.125 {CONTROLLER}\n222.20.76.74 {A100}\n"
            "::1 ip6-localhost ip6-loopback\n"
        )
        result = epic_cluster_hosts(original, HOSTS)
        self.assertEqual(result, (
            "127.0.0.1 localhost\n::1 ip6-localhost ip6-loopback\n"
            f"{BEGIN}\n192.168.77.251 {CONTROLLER}\n192.168.77.10 {A100}\n{END}\n"
        ))
        self.assertEqual(epic_cluster_hosts(result, HOSTS), result)

    def test_preserve_aliases_comments_and_unenrolled_hosts(self):
        other = "192.168.77.90\tepic-cluster-compute-rtx4070-02"
        original = (
            f"# {A100}\n127.0.0.1 localhost {A100.upper()}. alias # keep\n"
            f"127.0.1.1 {CONTROLLER} # note\n{other}"
        )
        result = epic_cluster_hosts(original, HOSTS)
        self.assertTrue(result.startswith(
            f"# {A100}\n127.0.0.1 localhost alias # keep\n# note\n{other}\n"
        ))

    def test_refresh_block_and_preserve_following_lines(self):
        original = epic_cluster_hosts("", HOSTS) + "127.0.0.1 localhost\n"
        new = {CONTROLLER: "192.168.77.250"}
        result = epic_cluster_hosts(original, new)
        self.assertEqual(result, epic_cluster_hosts("127.0.0.1 localhost\n", new))

    def test_reject_broken_markers(self):
        for original in (BEGIN, END, f"{END}\n{BEGIN}", f"{BEGIN}\n{BEGIN}\n{END}"):
            with self.assertRaises(ValueError):
                epic_cluster_hosts(original, HOSTS)

    def test_reject_unsafe_records(self):
        for records in (
            {}, {"localhost": "192.168.77.11"}, {A100: "222.20.76.74"},
            {A100: "192.168.77.255"}, {A100: "192.168.77.0"},
            {CONTROLLER: "192.168.77.10", A100: "192.168.77.10"},
        ):
            with self.assertRaises(ValueError):
                epic_cluster_hosts("", records)


if __name__ == "__main__":
    unittest.main()
