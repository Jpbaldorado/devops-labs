# Phase notes

Working log. Write down what broke and why — this is the part that turns a lab into an interview answer.

## Phase 1 — NetBox fundamentals

**Goal:** sites, racks, device types, devices, interfaces, cables, management IPs — all created from code, none clicked in the UI.

Key idea: device *types* carry interface *templates*. Create the template once, and every device of that type is born with its ports. That's why `seed_dcim.py` builds templates before devices.

- [ ] Stack running, superuser created
- [ ] `seed_dcim.py --dry-run` clean
- [ ] Devices visible in the rack elevation
- [ ] Cables show as connected

Notes:

## Phase 2 — IPAM

**Goal:** prefixes and VLANs, with the management subnet modelled properly.

Key idea: a prefix can be tied to a VLAN. Do that, and NetBox can answer "what subnet is VLAN 20?" without you remembering.

- [ ] VLANs 10/20/30/40 exist at the site
- [ ] Each prefix linked to its VLAN
- [ ] Management IPs show as children of 10.10.0.0/24

Notes:

## Phase 3 — Interface & VLAN assignments

**Goal:** access vs trunk, native vs tagged, expressed in data not clicks.

Watch out: NetBox interface `mode` values are `access`, `tagged`, `tagged-all`. A trunk's native VLAN is the `untagged_vlan` field — that trips people up.

- [ ] Access ports carry one untagged VLAN
- [ ] Uplinks are tagged with a native VLAN
- [ ] Interface list in the UI matches `lab.yml`

Notes:

## Phase 4 — Python + NetBox API

**Goal:** read from NetBox programmatically and produce something useful.

- [ ] `report_inventory.py` prints a table
- [ ] CSV export works
- [ ] You can explain what pynetbox does vs raw `requests`

Notes:

## Phase 5 — Jinja2

**Goal:** NetBox data in, valid Aruba CX config out.

Use `StrictUndefined`. A silently-empty variable in a network config is worse than a crash.

- [ ] Configs render for all three switches
- [ ] Trunk and access stanzas look right
- [ ] Diff two renders after changing `lab.yml` — only the intended lines move

Notes:

## Phase 6 — Ansible

**Goal:** NetBox is the inventory; playbooks push.

- [ ] `ansible-inventory --list` returns devices from NetBox
- [ ] Facts playbook reaches a switch
- [ ] Push runs in check mode first, always

Notes:

## Phase 7 — Docker + GitHub + CI/CD

**Goal:** the whole thing is reproducible from a clone.

- [ ] CI green on push
- [ ] Someone else could clone this and be running in 10 minutes
- [ ] No secrets in git history

Notes:
