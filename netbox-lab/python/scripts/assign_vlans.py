#!/usr/bin/env python3
"""Phase 3 — set interface mode, untagged VLAN, and tagged VLANs.

Reads `interface_assignments` from the lab file.

    python scripts/assign_vlans.py [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netbox_lab import expand_ports, get_client, load_lab

DRY_RUN = False


def vlan_lookup(nb, site_slug: str) -> dict[int, object]:
    site = nb.dcim.sites.get(slug=site_slug)
    return {v.vid: v for v in nb.ipam.vlans.filter(site_id=site.id)}


def main() -> None:
    global DRY_RUN
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--lab")
    args = parser.parse_args()

    DRY_RUN = args.dry_run
    if DRY_RUN:
        print("DRY RUN — nothing will be written\n")

    nb = get_client()
    lab = load_lab(args.lab)
    vlans = vlan_lookup(nb, lab["site"]["slug"])

    for assign in lab.get("interface_assignments", []):
        device = nb.dcim.devices.get(name=assign["device"])
        if device is None:
            print(f"! device {assign['device']} not found — run seed_dcim.py first")
            continue

        names = expand_ports(assign["ports"])
        print(f"{device.name}: {assign['ports']} -> {assign['mode']}")

        for name in names:
            iface = nb.dcim.interfaces.get(device_id=device.id, name=name)
            if iface is None:
                print(f"  ! no interface {name}")
                continue

            payload = {"mode": assign["mode"]}
            if assign.get("description"):
                payload["description"] = assign["description"]
            if assign.get("untagged_vlan") in vlans:
                payload["untagged_vlan"] = vlans[assign["untagged_vlan"]].id
            if assign.get("tagged_vlans"):
                payload["tagged_vlans"] = [
                    vlans[v].id for v in assign["tagged_vlans"] if v in vlans
                ]

            if DRY_RUN:
                print(f"  + would set {name}: {payload}")
                continue

            iface.update(payload)
            print(f"  ~ {name}")

    print("\nPhase 3 complete.")


if __name__ == "__main__":
    main()
