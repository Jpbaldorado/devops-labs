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

Log in, then click **admin** (top right) → **API Tokens** → **+ Add a token**.

Two things matter here:

- **Do not try to seed the token through the compose environment.** NetBox 4.6 stores tokens hashed, so a `SUPERUSER_API_TOKEN` set in `.env` never becomes a usable credential. The API returns `403 Invalid v1 token`, which reads like a format problem but really means "no such token".
- **Create a legacy/v1 token, not a v2 token.** v1 tokens are 40 hex characters and are sent as `Authorization: Token <token>`. v2 tokens look like `<id>.<secret>` and use `Authorization: Bearer`. pynetbox does not handle v2 yet ([pynetbox #756](https://github.com/netbox-community/pynetbox/issues/756)), so a v2 token fails against these scripts. v1 tokens are deprecated in 4.6 and slated for removal in 5.0 — revisit this when pynetbox catches up.

Paste the token into `python/.env` as `NETBOX_TOKEN`.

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
