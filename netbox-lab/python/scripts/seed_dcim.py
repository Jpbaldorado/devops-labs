#!/usr/bin/env python3
"""Phase 1 — create sites, racks, device types, devices, interfaces, cables.

Idempotent: re-running updates existing objects instead of duplicating them.

    python scripts/seed_dcim.py
    python scripts/seed_dcim.py --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netbox_lab import get_client, load_lab

DRY_RUN = False


def ensure(endpoint, lookup: dict, payload: dict, label: str):
    """Get-or-create-or-update a NetBox object. Returns the object."""
    existing = endpoint.get(**lookup)

    if existing is None:
        if DRY_RUN:
            print(f"  + would create {label}")
            return None
        obj = endpoint.create(payload)
        print(f"  + created {label}")
        return obj

    changed = {
        k: v
        for k, v in payload.items()
        if k not in {"slug"} and getattr(existing, k, None) != v
    }
    if changed and not DRY_RUN:
        existing.update(changed)
        print(f"  ~ updated {label} ({', '.join(changed)})")
    else:
        print(f"  = exists  {label}")
    return existing


def seed_site(nb, lab) -> None:
    print("Sites")
    site = lab["site"]
    ensure(
        nb.dcim.sites,
        {"slug": site["slug"]},
        {"name": site["name"], "slug": site["slug"], "status": site["status"]},
        site["name"],
    )

    print("Racks")
    for rack in lab.get("racks", []):
        site_obj = nb.dcim.sites.get(slug=rack["site"])
        ensure(
            nb.dcim.racks,
            {"name": rack["name"], "site_id": site_obj.id},
            {
                "name": rack["name"],
                "site": site_obj.id,
                "u_height": rack["u_height"],
                "width": rack["width"],
            },
            rack["name"],
        )


def seed_device_types(nb, lab) -> None:
    print("Manufacturers")
    for mfr in lab.get("manufacturers", []):
        ensure(
            nb.dcim.manufacturers,
            {"slug": mfr["slug"]},
            {"name": mfr["name"], "slug": mfr["slug"]},
            mfr["name"],
        )

    print("Device types")
    for dt in lab.get("device_types", []):
        mfr_obj = nb.dcim.manufacturers.get(slug=dt["manufacturer"])
        dt_obj = ensure(
            nb.dcim.device_types,
            {"slug": dt["slug"]},
            {
                "model": dt["model"],
                "slug": dt["slug"],
                "manufacturer": mfr_obj.id,
                "u_height": dt["u_height"],
            },
            dt["model"],
        )
        if dt_obj is None:
            continue
        _seed_interface_templates(nb, dt_obj, dt.get("interface_template", {}))


def _seed_interface_templates(nb, dt_obj, spec: dict) -> None:
    """Create interface templates on a device type so devices get ports."""
    if not spec:
        return

    groups = [
        (spec["pattern"], 1, spec["count"], spec["type"]),
    ]
    if "uplinks" in spec:
        up = spec["uplinks"]
        groups.append((up["pattern"], up["start"], up["count"], up["type"]))

    for pattern, start, count, iface_type in groups:
        for n in range(start, start + count):
            name = pattern.format(n=n)
            if nb.dcim.interface_templates.get(devicetype_id=dt_obj.id, name=name):
                continue
            if DRY_RUN:
                print(f"    + would create template {dt_obj.slug}:{name}")
                continue
            nb.dcim.interface_templates.create(
                {"device_type": dt_obj.id, "name": name, "type": iface_type}
            )
        print(f"    interfaces {pattern.format(n=start)}.. ({count} x {iface_type})")


def seed_roles(nb, lab) -> None:
    print("Device roles")
    for role in lab.get("device_roles", []):
        ensure(
            nb.dcim.device_roles,
            {"slug": role["slug"]},
            {"name": role["name"], "slug": role["slug"], "color": role["color"]},
            role["name"],
        )


def seed_devices(nb, lab) -> None:
    print("Devices")
    for dev in lab.get("devices", []):
        site_obj = nb.dcim.sites.get(slug=dev["site"])
        dt_obj = nb.dcim.device_types.get(slug=dev["device_type"])
        role_obj = nb.dcim.device_roles.get(slug=dev["role"])
        rack_obj = (
            nb.dcim.racks.get(name=dev["rack"], site_id=site_obj.id)
            if dev.get("rack")
            else None
        )

        payload = {
            "name": dev["name"],
            "device_type": dt_obj.id,
            "role": role_obj.id,
            "site": site_obj.id,
            "status": dev.get("status", "active"),
        }
        if rack_obj:
            payload |= {
                "rack": rack_obj.id,
                "position": dev.get("position"),
                "face": dev.get("face", "front"),
            }

        device = ensure(nb.dcim.devices, {"name": dev["name"]}, payload, dev["name"])
        if device and dev.get("mgmt_ip"):
            _assign_mgmt_ip(nb, device, dev["mgmt_ip"])


def _assign_mgmt_ip(nb, device, cidr: str) -> None:
    """Create the mgmt IP, bind it to a 'mgmt' interface, set it primary."""
    if DRY_RUN:
        print(f"    + would set mgmt IP {cidr} on {device.name}")
        return

    iface = nb.dcim.interfaces.get(device_id=device.id, name="mgmt")
    if iface is None:
        iface = nb.dcim.interfaces.create(
            {
                "device": device.id,
                "name": "mgmt",
                "type": "1000base-t",
                "mgmt_only": True,
            }
        )

    ip = nb.ipam.ip_addresses.get(address=cidr)
    if ip is None:
        ip = nb.ipam.ip_addresses.create(
            {
                "address": cidr,
                "status": "active",
                "assigned_object_type": "dcim.interface",
                "assigned_object_id": iface.id,
            }
        )
    elif ip.assigned_object_id != iface.id:
        ip.update(
            {
                "assigned_object_type": "dcim.interface",
                "assigned_object_id": iface.id,
            }
        )

    if device.primary_ip4 is None or device.primary_ip4.id != ip.id:
        device.update({"primary_ip4": ip.id})
    print(f"    mgmt IP {cidr} -> {device.name}")


def seed_cables(nb, lab) -> None:
    print("Cables")
    for cable in lab.get("cables", []):
        a_dev = nb.dcim.devices.get(name=cable["a"]["device"])
        b_dev = nb.dcim.devices.get(name=cable["b"]["device"])
        a_if = nb.dcim.interfaces.get(device_id=a_dev.id, name=cable["a"]["interface"])
        b_if = nb.dcim.interfaces.get(device_id=b_dev.id, name=cable["b"]["interface"])

        label = (
            f"{a_dev.name}:{a_if.name} <-> {b_dev.name}:{b_if.name}"
        )

        if a_if.cable is not None:
            print(f"  = exists  {label}")
            continue
        if DRY_RUN:
            print(f"  + would create {label}")
            continue

        nb.dcim.cables.create(
            {
                "a_terminations": [
                    {"object_type": "dcim.interface", "object_id": a_if.id}
                ],
                "b_terminations": [
                    {"object_type": "dcim.interface", "object_id": b_if.id}
                ],
                "type": cable.get("type", "cat6"),
                "status": cable.get("status", "connected"),
            }
        )
        print(f"  + created {label}")


def main() -> None:
    global DRY_RUN
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="show, don't write")
    parser.add_argument("--lab", help="path to lab YAML")
    args = parser.parse_args()

    DRY_RUN = args.dry_run
    if DRY_RUN:
        print("DRY RUN — nothing will be written\n")

    nb = get_client()
    lab = load_lab(args.lab)

    seed_site(nb, lab)
    seed_device_types(nb, lab)
    seed_roles(nb, lab)
    seed_devices(nb, lab)
    seed_cables(nb, lab)

    print("\nPhase 1 complete.")


if __name__ == "__main__":
    main()
