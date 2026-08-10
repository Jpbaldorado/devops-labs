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

from netbox_lab import Pending, get_client, load_lab, resolve

DRY_RUN = False
PRUNE = False


def find(endpoint, label: str, **lookup):
    """Look up a prerequisite object, dry-run aware."""
    return resolve(endpoint, label, dry_run=DRY_RUN, **lookup)


def _comparable(value):
    """Reduce a pynetbox attribute to something comparable with a payload value.

    Related objects come back as records (compare by id); choice fields come
    back as records too (compare by value). Without this every field looks
    changed on every run and we PATCH objects that are already correct.
    """
    if hasattr(value, "id"):
        return value.id
    if hasattr(value, "value"):
        return value.value
    return value


def ensure(endpoint, lookup: dict, payload: dict, label: str):
    """Get-or-create-or-update a NetBox object. Returns the object."""
    existing = endpoint.get(**lookup)

    if existing is None:
        if DRY_RUN:
            print(f"  + would create {label}")
            return Pending(label)
        obj = endpoint.create(payload)
        print(f"  + created {label}")
        return obj

    changed = {
        k: v
        for k, v in payload.items()
        if k not in {"slug"} and _comparable(getattr(existing, k, None)) != v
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
        site_obj = find(nb.dcim.sites, f"site {rack['site']}", slug=rack["site"])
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
        mfr_obj = find(
            nb.dcim.manufacturers,
            f"manufacturer {dt['manufacturer']}",
            slug=dt["manufacturer"],
        )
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
        _seed_interface_templates(nb, dt_obj, dt.get("interface_template", {}))


def templates_for(nb, dt_obj) -> list:
    """Return the interface templates belonging to one device type.

    NetBox ignores query parameters it does not recognise rather than
    rejecting them, so a filter name that drifted between versions returns
    *every* template instead of none. That failure is silent right up until
    devices sprout ports belonging to other models. Verify what came back
    instead of trusting the filter.
    """
    returned = list(nb.dcim.interface_templates.filter(devicetype_id=dt_obj.id))
    mine = [t for t in returned if _comparable(t.device_type) == dt_obj.id]

    if len(mine) != len(returned):
        print(
            f"    ! NetBox ignored the interface-template filter "
            f"({len(returned)} returned, {len(mine)} belong to {dt_obj.slug}) "
            "— filtering client-side"
        )
    return mine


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

    pending_type = DRY_RUN and isinstance(dt_obj, Pending)
    have = set() if pending_type else {t.name for t in templates_for(nb, dt_obj)}

    for pattern, start, count, iface_type in groups:
        if not pending_type:
            for n in range(start, start + count):
                name = pattern.format(n=n)
                if name in have:
                    continue
                if DRY_RUN:
                    print(f"    + would create template {dt_obj.slug}:{name}")
                    continue
                nb.dcim.interface_templates.create(
                    {"device_type": dt_obj.id, "name": name, "type": iface_type}
                )
        first, last = pattern.format(n=start), pattern.format(n=start + count - 1)
        print(f"    interfaces {first}-{last} ({count} x {iface_type})")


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
        site_obj = find(nb.dcim.sites, f"site {dev['site']}", slug=dev["site"])
        dt_obj = find(
            nb.dcim.device_types,
            f"device type {dev['device_type']}",
            slug=dev["device_type"],
        )
        role_obj = find(nb.dcim.device_roles, f"role {dev['role']}", slug=dev["role"])
        rack_obj = (
            find(
                nb.dcim.racks,
                f"rack {dev['rack']}",
                name=dev["rack"],
                site_id=site_obj.id,
            )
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
        _sync_interfaces(nb, device, dt_obj)
        if PRUNE:
            _prune_interfaces(nb, device, dt_obj)
        if dev.get("mgmt_ip"):
            _assign_mgmt_ip(nb, device, dev["mgmt_ip"])


def _sync_interfaces(nb, device, dt_obj) -> None:
    """Add any interfaces the device type defines but the device is missing.

    NetBox instantiates interfaces from device-type templates *when the device
    is created*. Templates added to the type afterwards do not propagate to
    devices that already exist — they keep whatever port list they were born
    with. Nothing warns you; you just find a device with no interfaces and
    cabling fails. So reconcile explicitly rather than trusting creation order.
    """
    if isinstance(device, Pending) or isinstance(dt_obj, Pending):
        return

    have = {i.name for i in nb.dcim.interfaces.filter(device_id=device.id)}
    missing = [t for t in templates_for(nb, dt_obj) if t.name not in have]

    if not missing:
        return
    if DRY_RUN:
        print(f"    + would add {len(missing)} interfaces from templates")
        return

    for tmpl in missing:
        nb.dcim.interfaces.create(
            {
                "device": device.id,
                "name": tmpl.name,
                "type": _comparable(tmpl.type),
            }
        )
    print(f"    + added {len(missing)} interfaces from templates")


def _prune_interfaces(nb, device, dt_obj) -> None:
    """Remove interfaces the device type does not define.

    Only runs with --prune. Refuses to delete anything that is cabled or
    carries an IP: an unexpected interface that is in use is a modelling
    question for a human, not something a seed script should silently bin.
    """
    if isinstance(device, Pending) or isinstance(dt_obj, Pending):
        return

    wanted = {t.name for t in templates_for(nb, dt_obj)}
    removed = 0

    for iface in nb.dcim.interfaces.filter(device_id=device.id):
        if iface.mgmt_only or iface.name in wanted:
            continue
        if iface.cable or getattr(iface, "count_ipaddresses", 0):
            print(f"    ! {iface.name} is not in {dt_obj.slug} but is in use — kept")
            continue
        if DRY_RUN:
            print(f"    - would delete {iface.name}")
            removed += 1
            continue
        iface.delete()
        removed += 1

    if removed:
        verb = "would remove" if DRY_RUN else "removed"
        print(f"    - {verb} {removed} interfaces not defined by {dt_obj.slug}")


def _assign_mgmt_ip(nb, device, cidr: str) -> None:
    """Create the mgmt IP, bind it to a 'mgmt' interface, set it primary."""
    if DRY_RUN:
        already = (
            not isinstance(device, Pending)
            and device.primary_ip4 is not None
            and str(device.primary_ip4) == cidr
        )
        verb = "= mgmt IP already" if already else "+ would set mgmt IP"
        print(f"    {verb} {cidr} on {device.name}")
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
        ends = []
        for side in ("a", "b"):
            dev_name = cable[side]["device"]
            if_name = cable[side]["interface"]
            dev = find(nb.dcim.devices, f"device {dev_name}", name=dev_name)
            iface = find(
                nb.dcim.interfaces,
                f"{dev_name}:{if_name}",
                device_id=dev.id,
                name=if_name,
            )
            if isinstance(iface, Pending):
                iface.name = if_name
            ends.append((dev_name, if_name, iface))

        (a_name, a_if_name, a_if), (b_name, b_if_name, b_if) = ends
        label = f"{a_name}:{a_if_name} <-> {b_name}:{b_if_name}"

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
    global DRY_RUN, PRUNE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="show, don't write")
    parser.add_argument("--lab", help="path to lab YAML")
    parser.add_argument(
        "--prune",
        action="store_true",
        help="delete device interfaces the device type does not define "
        "(skips anything cabled or addressed)",
    )
    args = parser.parse_args()

    DRY_RUN = args.dry_run
    PRUNE = args.prune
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
