"""Render a single /etc/hosts update, preserving unrelated names and comments."""

from ipaddress import IPv4Address, IPv4Network
import re


BEGIN = "# BEGIN ANSIBLE MANAGED EPIC CLUSTER HOSTS"
END = "# END ANSIBLE MANAGED EPIC CLUSTER HOSTS"
LAN = IPv4Network("192.168.77.0/24")


def epic_cluster_hosts(original, records):
    if not records or len(set(records.values())) != len(records):
        raise ValueError("EPIC hosts require distinct internal addresses")
    block = [BEGIN]
    for name, address in records.items():
        if not re.fullmatch(r"epic-cluster-[a-z0-9-]+", name):
            raise ValueError(f"Invalid EPIC hostname: {name}")
        ip = IPv4Address(address)
        if ip not in LAN or ip in (LAN.network_address, LAN.broadcast_address):
            raise ValueError(f"Invalid EPIC LAN address for {name}: {address}")
        block.append(f"{address} {name}")
    block.append(END)

    lines = original.splitlines(keepends=True)
    markers = [i for i, line in enumerate(lines) if line.strip() in (BEGIN, END)]
    if markers:
        if [lines[i].strip() for i in markers] != [BEGIN, END]:
            raise ValueError("Incomplete or duplicate EPIC hosts block")
        del lines[markers[0]:markers[1] + 1]

    output = []
    for line in lines:
        data, _, comment = line.partition("#")
        fields = data.split()
        names = fields[1:]
        kept = [name for name in names if name.lower().rstrip(".") not in records]
        if kept == names:
            output.append(line)
        elif kept:
            output.append(" ".join([fields[0], *kept]) + (" #" + comment if "#" in line else "\n"))
        elif "#" in line:
            output.append("#" + comment)

    prefix = "".join(output)
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    return prefix + "\n".join(block) + "\n"


class FilterModule:
    def filters(self):
        return {"epic_cluster_hosts": epic_cluster_hosts}
