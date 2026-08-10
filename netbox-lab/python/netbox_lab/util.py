"""Small helpers with no NetBox dependency, so they're easy to unit test."""

from __future__ import annotations

import re


def slugify(value: str) -> str:
    """Convert a display name into a NetBox-safe slug."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower())
    return slug.strip("-")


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
