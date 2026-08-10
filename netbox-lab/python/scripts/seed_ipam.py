#!/usr/bin/env python3
"""Phase 2 — create VLANs, prefixes, and link them.

    python scripts/seed_ipam.py [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netbox_lab import Pending, get_client, load_lab, resolve, slugify

DRY_RUN = False


def find(endpoint, label: str, **lookup):
    """Look up a prerequisite object, dry-run aware."""
    return resolve(endpoint, label, dry_run=DRY_RUN, **lookup)


def seed_vlans(nb, lab) -> dict[int, object]:
    print("VLANs")
    vlan_objs: dict[int, object] = {}

    for vlan in lab.get("vlans", []):
        site_obj = find(nb.dcim.sites, f"site {vlan['site']}", slug=vlan["site"])
        existing = (
            None
            if isinstance(site_obj, Pending)
            else nb.ipam.vlans.get(vid=vlan["vid"], site_id=site_obj.id)
        )

        payload = {
            "vid": vlan["vid"],
            "name": vlan["name"],
            "site": site_obj.id,
            "status": vlan.get("status", "active"),
        }

        if existing is None:
            if DRY_RUN:
                print(f"  + would create VLAN {vlan['vid']} {vlan['name']}")
                vlan_objs[vlan["vid"]] = Pending(f"VLAN {vlan['vid']}")
                continue
            existing = nb.ipam.vlans.create(payload)
            print(f"  + created VLAN {vlan['vid']} {vlan['name']}")
        elif existing.name != vlan["name"]:
            if not DRY_RUN:
                existing.update({"name": vlan["name"]})
            print(f"  ~ renamed VLAN {vlan['vid']} -> {vlan['name']}")
        else:
            print(f"  = exists  VLAN {vlan['vid']} {vlan['name']}")

        vlan_objs[vlan["vid"]] = existing

    return vlan_objs


def seed_prefix_roles(nb, lab) -> None:
    print("Prefix roles")
    roles = {p["role"] for p in lab.get("prefixes", []) if p.get("role")}
    for role in sorted(roles):
        slug = slugify(role)
        if nb.ipam.roles.get(slug=slug):
            print(f"  = exists  {role}")
            continue
        if DRY_RUN:
            print(f"  + would create role {role}")
            continue
        nb.ipam.roles.create({"name": role.replace("-", " ").title(), "slug": slug})
        print(f"  + created role {role}")


def seed_prefixes(nb, lab, vlan_objs) -> None:
    print("Prefixes")
    for pfx in lab.get("prefixes", []):
        site_obj = find(nb.dcim.sites, f"site {pfx['site']}", slug=pfx["site"])
        payload = {
            "prefix": pfx["prefix"],
            "status": "active",
            "description": pfx.get("description", ""),
            "scope_type": "dcim.site",
            "scope_id": site_obj.id,
        }
        if pfx.get("role"):
            role_obj = nb.ipam.roles.get(slug=slugify(pfx["role"]))
            if role_obj:
                payload["role"] = role_obj.id
        if pfx.get("vlan") and pfx["vlan"] in vlan_objs:
            payload["vlan"] = vlan_objs[pfx["vlan"]].id

        existing = nb.ipam.prefixes.get(prefix=pfx["prefix"])
        if existing is None:
            if DRY_RUN:
                print(f"  + would create {pfx['prefix']}")
                continue
            nb.ipam.prefixes.create(payload)
            print(f"  + created {pfx['prefix']}  {pfx.get('description', '')}")
        else:
            if not DRY_RUN:
                existing.update(payload)
            print(f"  = exists  {pfx['prefix']}")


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

    vlan_objs = seed_vlans(nb, lab)
    seed_prefix_roles(nb, lab)
    seed_prefixes(nb, lab, vlan_objs)

    print("\nPhase 2 complete.")


if __name__ == "__main__":
    main()
