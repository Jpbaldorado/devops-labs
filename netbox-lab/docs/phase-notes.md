# Phase notes

Working log. Write down what broke and why — this is the part that turns a lab into an interview answer.

## Phase 1 — NetBox fundamentals

**Goal:** sites, racks, device types, devices, interfaces, cables, management IPs — all created from code, none clicked in the UI.

Key idea: device *types* carry interface *templates*. Create the template once, and every device of that type is born with its ports. That's why `seed_dcim.py` builds templates before devices.

- [x] Stack running, superuser created
- [x] `seed_dcim.py --dry-run` clean
- [ ] Devices visible in the rack elevation
- [ ] Cables show as connected

Notes:

**API tokens changed in NetBox 4.6.** Seeding `SUPERUSER_API_TOKEN` through the
compose environment no longer works — tokens are stored hashed, so the value
never becomes a usable credential and the API answers `403 Invalid v1 token`.
That message is misleading: it means "no token matches", not "wrong format".
Tokens now have to be created in the UI. There are two kinds, and it matters
which you pick: v1 (40 hex chars, `Authorization: Token`) and v2
(`<id>.<secret>`, `Authorization: Bearer`). pynetbox only speaks v1 today.
v1 is deprecated and disappears in NetBox 5.0, so this is a temporary answer.

**NetBox ignores filter parameters it does not recognise.** The worst bug of
the phase, because it failed silently in the direction of doing too much. A
24-port access switch showed up in the UI with 25GbE ports at 1/1/29-1/1/48 —
the core switch's ports. Cause: `interface_templates.filter(devicetype_id=...)`
was not filtering at all, so every device got stamped with every template in
the database. NetBox drops unknown query params rather than returning 400, so
there is no error to notice; you only find out when the data looks wrong.

The lesson generalises well beyond NetBox: **a filter you have not verified is
a filter you do not have.** `templates_for()` now checks that everything
returned actually belongs to the device type asked for, filters client-side if
not, and says so loudly. Also added `--prune` to remove interfaces a device
type does not define — it refuses to delete anything cabled or addressed,
because an unexpected interface that is *in use* is a question for a human.

**Interface templates only apply at device creation.** Cabling failed with
"could not find core-sw-01:1/1/1" even though the device type clearly defined
24 ports. NetBox instantiates interfaces from device-type templates *when the
device record is created*. Add templates to a type later and existing devices
keep the port list they were born with — silently. Creation order in a seed
script is therefore load-bearing, which is fragile. `_sync_interfaces()` now
reconciles each device against its type's templates on every run instead, so
the script no longer depends on having gotten the order right the first time.

**Comparing NetBox objects to a payload needs normalising.** Every object
reported `~ updated` on every run. pynetbox returns related objects as records
and choice fields as records too, so `existing.site != payload["site"]` was
comparing a record against an integer ID and always disagreeing — meaning a
pointless PATCH per object per run. `_comparable()` reduces records to `.id`
or `.value` first. Idempotent now means idempotent, not "converges anyway".

**Dry runs need placeholder objects.** The first `--dry-run` crashed with
`AttributeError: 'NoneType' object has no attribute 'id'`. Obvious in
hindsight: a dry run creates nothing, so the rack lookup for the site the run
"just created" returns None. The fix is a `Pending` placeholder returned by
`resolve()` — it answers any attribute with None and carries `id = 0`, so the
script can walk the entire dependency chain and print the full plan instead of
dying at the first link. Worth remembering as a general shape: dry-run modes
have to model the world *after* the run, not the world as it is.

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

- [x] Configs render for all three switches
- [x] Trunk and access stanzas look right
- [ ] Diff two renders after changing `lab.yml` — only the intended lines move

Notes:

**Sort interface names naturally, not lexicographically.** First render came
out 1/1/1, 1/1/10, 1/1/11 … 1/1/2, 1/1/20. A switch would not care, but the
whole value of generated configs is being able to diff them — before and after
a change, or against what is actually running. Interleaved ports make that
diff unreadable, which quietly destroys the reason for generating configs in
the first place. `natural_key()` splits digit runs and compares them as
numbers.

Rendering also turned out to be the best end-to-end test of Phases 1-3: wrong
VLANs, missing interfaces, and the leaked device-type ports would all have
shown up here as wrong config text. Worth running after any data change.

**Open question:** unused ports currently render as `no routing` with no VLAN.
Real deployments usually shut unused ports. Decide whether the lab should
model that (probably yes — it is a security posture question, and modelling it
in `lab.yml` is more interesting than leaving ports undefined).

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
