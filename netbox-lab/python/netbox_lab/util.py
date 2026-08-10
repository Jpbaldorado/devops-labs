"""Small helpers with no NetBox dependency, so they're easy to unit test."""

from __future__ import annotations

import re


def slugify(value: str) -> str:
    """Convert a display name into a NetBox-safe slug."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower())
    return slug.strip("-")


def srl_interface(name: str) -> str:
    """Translate an Aruba CX interface name into containerlab's SR Linux form.

    The lab is modelled on Aruba hardware (1/1/25 = slot/module/port) but is
    simulated with SR Linux, which names ports ethernet-1/25 and which
    containerlab abbreviates to e1-25. Keeping the translation in one tested
    function means the topology file and NetBox cannot silently disagree
    about which ports are cabled together.

        >>> srl_interface("1/1/25")
        'e1-25'
    """
    parts = name.split("/")
    if len(parts) != 3:
        raise ValueError(f"Expected an Aruba slot/module/port name, got {name!r}")
    _slot, module, port = parts
    return f"e{module}-{port}"


def natural_key(name: str) -> tuple:
    """Sort key that orders 1/1/2 before 1/1/10.

    Interface names sort lexicographically by default, which interleaves
    1/1/1, 1/1/10, 1/1/11 ... 1/1/2. Harmless to a switch, but it makes a
    diff between two generated configs unreadable, and diffs are the whole
    point once configs are being pushed. Split digit runs and compare those
    numerically.
    """
    return tuple(
        int(part) if part.isdigit() else part
        for part in re.split(r"(\d+)", name)
    )


class Pending:
    """Stand-in for an object that a dry run would have created.

    During a dry run nothing is written, so later lookups for objects the
    run "created" come back empty and dependent code explodes on `.id`.
    A Pending answers any attribute access instead, letting the rest of a
    seed script walk the whole dependency chain and report what it would do.
    """

    id = 0

    def __init__(self, label: str) -> None:
        self.name = label
        self.slug = label

    def __getattr__(self, item: str):  # only called for attributes not set above
        return None

    def __repr__(self) -> str:
        return f"<Pending {self.name}>"


def resolve(endpoint, label: str, dry_run: bool = False, **lookup):
    """Fetch an object that an earlier step should have created.

    Returns the object, a Pending placeholder during a dry run, or exits with
    a message naming what is missing — which beats an AttributeError on None.
    """
    obj = endpoint.get(**lookup)
    if obj is not None:
        return obj
    if dry_run:
        return Pending(label)
    raise SystemExit(
        f"Could not find {label} in NetBox (looked up {lookup}). "
        "Run the earlier seed steps first."
    )


def expand_ports(spec: str) -> list[str]:
    """Expand an interface spec into a list of interface names.

    Handles a single port, a hyphenated range where only the last numeric
    component differs, and comma-separated combinations of both.

        >>> expand_ports("1/1/1-1/1/3")
        ['1/1/1', '1/1/2', '1/1/3']
        >>> expand_ports("1/1/25")
        ['1/1/25']
        >>> expand_ports("1/1/1-1/1/2, 1/1/48")
        ['1/1/1', '1/1/2', '1/1/48']
    """
    names: list[str] = []

    for chunk in (c.strip() for c in spec.split(",") if c.strip()):
        if "-" not in chunk:
            names.append(chunk)
            continue

        start, end = (part.strip() for part in chunk.split("-", 1))
        start_parts = start.split("/")
        end_parts = end.split("/")

        if len(start_parts) != len(end_parts) or start_parts[:-1] != end_parts[:-1]:
            raise ValueError(
                f"Range {chunk!r} must vary only in its last component "
                f"(e.g. 1/1/1-1/1/12)."
            )

        prefix = "/".join(start_parts[:-1])
        first, last = int(start_parts[-1]), int(end_parts[-1])
        if first > last:
            raise ValueError(f"Range {chunk!r} runs backwards.")

        for n in range(first, last + 1):
            names.append(f"{prefix}/{n}" if prefix else str(n))

    return names
