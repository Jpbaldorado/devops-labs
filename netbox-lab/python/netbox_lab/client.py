"""NetBox connection and lab-file loading."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pynetbox
import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LAB_FILE = REPO_ROOT / "data" / "lab.yml"


def get_client() -> pynetbox.api:
    """Return an authenticated pynetbox API client.

    Reads NETBOX_URL and NETBOX_TOKEN from the environment (or python/.env).
    """
    load_dotenv(REPO_ROOT / "python" / ".env")

    url = os.getenv("NETBOX_URL")
    token = os.getenv("NETBOX_TOKEN")

    if not url or not token:
        raise SystemExit(
            "NETBOX_URL and NETBOX_TOKEN must be set.\n"
            "  cp python/.env.example python/.env  and fill it in."
        )

    nb = pynetbox.api(url, token=token)
    if os.getenv("NETBOX_VERIFY_SSL", "true").lower() in {"0", "false", "no"}:
        import requests

        session = requests.Session()
        session.verify = False
        nb.http_session = session

    return nb


def load_lab(path: str | Path | None = None) -> dict[str, Any]:
    """Load and return the lab definition YAML."""
    lab_path = Path(path) if path else DEFAULT_LAB_FILE
    if not lab_path.exists():
        raise SystemExit(f"Lab file not found: {lab_path}")
    with lab_path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)
