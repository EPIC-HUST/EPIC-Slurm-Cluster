"""Adopt the controller's existing grant without claiming other SSH keys."""

import base64


BEGIN = "# BEGIN ANSIBLE MANAGED EPIC ADMIN KEY"
END = "# END ANSIBLE MANAGED EPIC ADMIN KEY"


def _ed25519(line):
    fields = line.split(None, 2)
    if len(fields) < 2 or fields[0] != "ssh-ed25519":
        raise ValueError("Expected one unrestricted Ed25519 public key")
    blob = base64.b64decode(fields[1], validate=True)
    if len(blob) != 51 or not blob.startswith(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"):
        raise ValueError("Invalid Ed25519 public key")
    return fields[1]


def epic_bootstrap_keys(original, public_key, controller):
    """Preserve all unmanaged lines, including comments and key options."""
    if len(public_key.splitlines()) != 1 or len(controller.split()) != 1:
        raise ValueError("Expected one controller and one public key")
    blob = _ed25519(public_key)
    owner = f"administrator@{controller}"
    block = f"{BEGIN}\nssh-ed25519 {blob} {owner}\n{END}\n"
    lines = original.splitlines(keepends=True)
    markers = [i for i, line in enumerate(lines) if line.strip() in (BEGIN, END)]
    if markers:
        if (len(markers) != 2 or markers[1] != markers[0] + 2
                or [lines[i].strip() for i in markers] != [BEGIN, END]):
            raise ValueError("Malformed or duplicate administrator SSH block")
        current = lines[markers[0] + 1]
        existing = _ed25519(current)
        if current.split() != ["ssh-ed25519", existing, owner]:
            raise ValueError("Unexpected key in administrator SSH block")
        if existing != blob:
            raise ValueError("Controller key changed. Review the old grant before rotation.")
        start, stop = markers[0], markers[1] + 1
    else:
        start = stop = len(lines)

    # Never turn a restricted grant (from=, command=, etc.) into an unrestricted one.
    for i, line in enumerate(lines):
        if start <= i < stop or line.lstrip().startswith("#") or blob not in line:
            continue
        if markers or start != len(lines) or line.split()[:2] != ["ssh-ed25519", blob]:
            raise ValueError("Duplicate or restricted controller key outside the managed block")
        start, stop = i, i + 1

    prefix = "".join(lines[:start])
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    return prefix + block + "".join(lines[stop:])


class FilterModule:
    def filters(self):
        return {"epic_bootstrap_keys": epic_bootstrap_keys}
