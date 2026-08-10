# Setup

## Prerequisites

- Docker Desktop (or Docker Engine + Compose v2)
- Python 3.10+
- Git

## 1. NetBox

```bash
cd deploy
cp .env.example .env
```

Edit `.env`. At minimum change `POSTGRES_PASSWORD`, `SUPERUSER_PASSWORD`, and `SECRET_KEY`. Generate a key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Then:

```bash
docker compose up -d
docker compose logs -f netbox   # first boot runs migrations; wait for "Listening"
```

NetBox is at <http://localhost:8000>.

**Common first-boot issues**

| Symptom | Cause | Fix |
|---|---|---|
| `SECRET_KEY` error on start | key shorter than 50 chars | generate a longer one |
| netbox restarts in a loop | postgres not ready | `docker compose logs postgres`; the healthcheck should handle it, give it 60s |
| 8000 already in use | something else on the port | change the left side of `"8000:8080"` |

## 2. API token

Log in, then **Admin → API Tokens → Add**. Or use `SUPERUSER_API_TOKEN` from `.env`, which is created automatically on first boot.

## 3. Python environment

```bash
cd python
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux/mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # paste NETBOX_TOKEN
```

Verify the connection:

```bash
python -c "from netbox_lab import get_client; print(get_client().status())"
```

## 4. Seed and verify

Always dry-run first:

```bash
python scripts/seed_dcim.py --dry-run
python scripts/seed_dcim.py

python scripts/seed_ipam.py --dry-run
python scripts/seed_ipam.py

python scripts/assign_vlans.py --dry-run
python scripts/assign_vlans.py

python scripts/report_inventory.py
```

## 5. Render configs

```bash
python scripts/render_configs.py --stdout          # eyeball it
python scripts/render_configs.py --output ../build/
```

## 6. Ansible (when you have real switches)

```bash
cd ansible
ansible-galaxy collection install -r requirements.yml
export NETBOX_URL=http://localhost:8000
export NETBOX_TOKEN=...
export ARUBA_USER=admin
export ARUBA_PASSWORD=...

ansible-inventory --list          # confirm NetBox is feeding the inventory
ansible-playbook playbooks/facts.yml
ansible-playbook playbooks/push_config.yml            # dry run
ansible-playbook playbooks/push_config.yml -e apply=true
```

## Resetting

```bash
cd deploy
docker compose down -v    # -v wipes the database. You will lose everything.
docker compose up -d
```

That's the fastest way to re-test the seed scripts from zero, which is exactly what you want when learning.
