#!/usr/bin/env python3
"""Phase 4 — pull an inventory report out of NetBox.

    python scripts/report_inventory.py
    python scripts/report_inventory.py --csv inventory.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netbox_lab import get_client

COLUMNS = ["name", "role", "device_type", "site", "rack", "position", "mgmt_ip", "status"]


def collect(nb) -> list[dict]:
    rows = []
    for d in nb.dcim.devices.all():
        rows.append(
            {
                "name": d.name,
                "role": str(d.role) if d.role else "",
                "device_type": str(d.device_type),
                "site": str(d.site),
                "rack": str(d.rack) if d.rack else "",
                "position": d.position or "",
                "mgmt_ip": str(d.primary_ip4) if d.primary_ip4 else "",
                "status": str(d.status),
            }
        )
    return sorted(rows, key=lambda r: r["name"])


def print_table(rows: list[dict]) -> None:
    if not rows:
        print("No devices in NetBox yet. Run scripts/seed_dcim.py.")
        return

    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in COLUMNS}
    header = "  ".join(c.upper().ljust(widths[c]) for c in COLUMNS)
    print(header)
    print("-" * len(header))
    for r in rows:
        print("  ".join(str(r[c]).ljust(widths[c]) for c in COLUMNS))


def print_summary(nb) -> None:
    print("\nSummary")
    print(f"  devices   {nb.dcim.devices.count()}")
    print(f"  interfaces{nb.dcim.interfaces.count():>4}")
    print(f"  cables    {nb.dcim.cables.count()}")
    print(f"  vlans     {nb.ipam.vlans.count()}")
    print(f"  prefixes  {nb.ipam.prefixes.count()}")
    print(f"  ip addrs  {nb.ipam.ip_addresses.count()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", help="also write rows to this CSV file")
    args = parser.parse_args()

    nb = get_client()
    rows = collect(nb)
    print_table(rows)
    print_summary(nb)

    if args.csv:
        out = Path(args.csv)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
