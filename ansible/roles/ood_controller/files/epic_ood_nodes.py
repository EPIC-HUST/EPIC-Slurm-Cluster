"""Publish a private node snapshot for each OOD user from the deployed registry."""

from datetime import datetime
import json
from fractions import Fraction
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from zoneinfo import ZoneInfo

import yaml


def gpu_capacity(fields):
    """Represent free GPUs in integer shards, including partially occupied cards."""
    def tres(key):
        return dict(item.split("=", 1) for item in fields.get(key, "").split(",") if "=" in item)

    configured = tres("CfgTRES")
    allocated = tres("AllocTRES")
    total = configured.get("gres/gpu")
    if total is None:
        counts = re.findall(r"(?:^|,)gpu:(?:[^,:()]+:)?(\d+)(?=,|\(|$)", fields.get("Gres", ""))
        if not counts:
            return (None, None) if "gpu:" in fields.get("Gres", "") else (0, 0)
        total = sum(map(int, counts))
    total = int(total)
    if not total:
        return 0, 0
    shards = int(configured.get("gres/shard", "0"))
    whole = int(allocated.get("gres/gpu", "0"))
    used = int(allocated.get("gres/shard", "0"))
    if "AllocTRES" not in fields or shards % total or (used and not shards):
        return None, total
    scale = shards // total or 1
    return total - whole - Fraction(used, scale), total


def capacity(free, total):
    """Return an exact mixed number and a separate numeric progress value."""
    if free is None or total is None:
        return {"whole": None, "total": total}
    free = max(0, min(free, total))
    result = {"whole": int(free), "total": total,
              "percent": round(float(free) * 100 / total, 2) if total else 0}
    fraction = free % 1
    if fraction:
        result.update(numerator=fraction.numerator, denominator=fraction.denominator)
    return result


def node_status(fields):
    flags = fields.get("State", "UNKNOWN").split("+")
    state = flags[0]
    if "DRAIN" in flags:
        state = "DRAINING" if state in ("ALLOCATED", "MIXED") else "DRAINED"
    elif set(flags).intersection({"NOT_RESPONDING", "NO_RESPOND", "POWERED_DOWN", "FAIL", "MAINT"}):
        state = "OFFLINE"
    accepting = state in ("IDLE", "MIXED", "ALLOCATED") and len(flags) == 1
    if not accepting and state == flags[0] and len(flags) > 1:
        state = flags[1]
    cpus = int(fields.get("CPUEfctv", fields["CPUTot"]))
    cpu_free = cpus - int(fields["CPUAlloc"])
    free, total = gpu_capacity(fields)
    if not accepting:
        free = cpu_free = None if state == "UNKNOWN" else 0
    return {"state": state, "cpu": capacity(cpu_free, cpus), "gpu": capacity(free, total)}


def parse_nodes(output):
    nodes = {}
    for line in output.splitlines():
        # Free-form reasons can contain text resembling Slurm fields.
        fields = dict(item.split("=", 1) for item in line.split(" Reason=", 1)[0].split() if "=" in item)
        try:
            nodes[fields["NodeName"]] = node_status(fields)
        except (ValueError, KeyError):
            continue
    return nodes


def visible_nodes(user, expired, nodes, today):
    if (user["disabled"] or user["name"] in expired or
            (user.get("expires_at") and str(user["expires_at"]) <= today)):
        return []
    rows = []
    for host, access in sorted(user["access"].items()):
        rights = [right for right in ("ssh", "slurm") if right in access]
        if rights:
            rows.append(dict(nodes.get(host, {"state": "UNKNOWN"}), host=host, access=rights))
    return rows


def publish(directory, registry, nodes, timestamp):
    today = datetime.fromtimestamp(timestamp, ZoneInfo("Asia/Shanghai")).date().isoformat()
    expired = set(registry.get("expired_users", []))
    keep = set()
    for user in registry["cluster_users"]:
        uid = user["uid"]
        if type(uid) is not int or not 10000 <= uid < 20000 or user["gid"] != uid:
            raise ValueError("Expected an EPIC private primary group")
        path = directory / f"{uid}.json"
        keep.add(path)
        report = dict(user=user["name"], timestamp=timestamp,
                      nodes=visible_nodes(user, expired, nodes, today))
        # Root owns the file and directory. Only this user's private group can read it.
        with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as out:
            tmp = Path(out.name)
            try:
                json.dump(report, out)
                out.flush()
                os.fchown(out.fileno(), -1, uid)
                os.fchmod(out.fileno(), 0o640)
                os.replace(tmp, path)
            finally:
                tmp.unlink(missing_ok=True)
    for path in directory.glob("*.json"):
        if path not in keep:
            path.unlink()


if __name__ == "__main__":
    registry = yaml.safe_load(Path("/srv/epic/registry/applied.yml").read_text(encoding="utf-8"))
    output = subprocess.run(["/usr/bin/scontrol", "--oneliner", "show", "nodes"],
                            capture_output=True, text=True, check=True, timeout=8).stdout
    publish(Path("/run/epic-ood-nodes"), registry, parse_nodes(output), int(time.time()))
