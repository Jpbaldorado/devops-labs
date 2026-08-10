#!/usr/bin/env python3
"""Phase 5 — render Aruba CX configs from NetBox data via Jinja2.

    python scripts/render_configs.py --output ../build/
    python scripts/render_configs.py --device acc-sw-01
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netbox_lab import get_client, natural_key
from netbox_lab.client import REPO_ROOT

TEMPLATE_DIR = REPO_ROOT / "templates" / "aruba_cx"


def build_context(nb, device) -> dict:
    """Turn a NetBox device into the flat dict the template expects."""
    interfaces = []
    for iface in nb.dcim.interfaces.filter(device_id=device.id):
        if iface.mgmt_only:
            continue
        interfaces.append(
            {
                "name": iface.name,
                "description": iface.description or "",
                "mode": str(iface.mode) if iface.mode else None,
                "enabled": iface.enabled,
                "untagged_vlan": iface.untagged_vlan.vid if iface.untagged_vlan else None,
                "tagged_vlans": sorted(v.vid for v in iface.tagged_vlans),
            }
        )

    vlans = [
        {"vid": v.vid, "name": v.name}
        for v in sorted(nb.ipam.vlans.filter(site_id=device.site.id), key=lambda v: v.vid)
    ]

    mgmt_ip = str(device.primary_ip4).split("/") if device.primary_ip4 else ["", ""]

    return {
        "hostname": device.name,
        "site": str(device.site),
        "role": str(device.role) if device.role else "",
        "model": str(device.device_type),
        "mgmt_address": mgmt_ip[0],
        "mgmt_prefixlen": mgmt_ip[1] if len(mgmt_ip) > 1 else "",
        "vlans": vlans,
        "interfaces": sorted(interfaces, key=lambda i: natural_key(i["name"])),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(REPO_ROOT / "build"))
    parser.add_argument("--device", help="render one device instead of all")
    parser.add_argument("--template", default="switch.j2")
    parser.add_argument("--stdout", action="store_true", help="print instead of writing")
    args = parser.parse_args()

    nb = get_client()
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    template = env.get_template(args.template)

    devices = (
        [nb.dcim.devices.get(name=args.device)]
        if args.device
        else list(nb.dcim.devices.all())
    )
    devices = [d for d in devices if d is not None]

    if not devices:
        raise SystemExit("No devices found. Run scripts/seed_dcim.py first.")

    out_dir = Path(args.output)
    if not args.stdout:
        out_dir.mkdir(parents=True, exist_ok=True)

    for device in devices:
        config = template.render(**build_context(nb, device))
        if args.stdout:
            print(f"\n{'=' * 60}\n{device.name}\n{'=' * 60}")
            print(config)
        else:
            path = out_dir / f"{device.name}.cfg"
            path.write_text(config, encoding="utf-8")
            print(f"wrote {path}")


if __name__ == "__main__":
    main()
