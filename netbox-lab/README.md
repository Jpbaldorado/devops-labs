# netbox-lab

NetBox as the single source of truth for an Aruba switching lab, with Python, Jinja2, and Ansible driving configuration.

Part of [devops-labs](../README.md).

## Phases

| Phase | Topic | Where it lives | Status |
|---|---|---|---|
| 1 | NetBox fundamentals — devices, interfaces, cables, racks, mgmt IPs | `python/scripts/seed_dcim.py` | in progress |
| 2 | IPAM — prefixes, VLANs, mgmt subnet | `python/scripts/seed_ipam.py` | in progress |
| 3 | Interface & VLAN assignments — access, trunk, native, tagged | `python/scripts/assign_vlans.py` | in progress |
| 4 | Python + NetBox API — auth, retrieval, reports | `python/netbox_lab/` | in progress |
| 5 | Jinja2 — generate Aruba CX configs | `templates/aruba_cx/` | in progress |
| 6 | Ansible — push configs to switches | `ansible/`, `containerlab/` | in progress |
| 7 | Docker + GitHub + CI/CD | `deploy/`, `../.github/workflows/` | in progress |

## Layout

```
deploy/                 NetBox stack (Docker Compose)
containerlab/           virtual switches matching what NetBox says exists
python/
  netbox_lab/           reusable client + helpers
  scripts/              runnable seed / report / render scripts
templates/aruba_cx/     Jinja2 config templates
ansible/                inventory, playbooks, group_vars
data/                   lab definition (YAML) — edit this, not the scripts
docs/                   runbooks and notes
```

## Quick start

```bash
# 1. Bring up NetBox
cd deploy
cp .env.example .env          # edit the secrets
docker compose up -d
# NetBox: http://localhost:8000

# 2. Create an API token in the NetBox UI, then:
cd ../python
cp .env.example .env          # paste NETBOX_TOKEN
pip install -r requirements.txt

# 3. Seed the lab
python scripts/seed_dcim.py
python scripts/seed_ipam.py
python scripts/assign_vlans.py

# 4. Report on what's there
python scripts/report_inventory.py

# 5. Render switch configs from NetBox data
python scripts/render_configs.py --stdout
```

Every seed script accepts `--dry-run`. Use it first, every time.

## The lab

Defined entirely in `data/lab.yml`: one site, one rack, two Aruba CX 6300M access switches and one CX 8325 core, a management subnet, and four VLANs. Change that file and re-run the seed scripts rather than clicking through the NetBox UI — that's the whole point of the exercise.

## Conventions

- **NetBox is authoritative.** Nothing is hand-edited on a switch. If reality and NetBox disagree, NetBox wins and the config gets re-pushed.
- **Scripts are idempotent.** Re-running a seed script updates rather than duplicates.
- **Secrets never get committed.** `.env` files are gitignored; `.env.example` shows the shape.

## Docs

- [`docs/setup.md`](docs/setup.md) — full environment setup
- [`docs/phase-notes.md`](docs/phase-notes.md) — what was learned per phase
