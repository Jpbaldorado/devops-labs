"""Dry runs must survive an empty NetBox.

The seed scripts look up objects that earlier steps create. On a dry run
nothing is written, so every one of those lookups comes back empty. These
tests drive the scripts against a NetBox that returns None for everything --
the exact condition that used to raise AttributeError on None.id.
"""

import runpy
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))

from netbox_lab.util import Pending, resolve  # noqa: E402


class EmptyEndpoint:
    """Every lookup misses; nothing can be created."""

    def get(self, **kwargs):
        return None

    def filter(self, **kwargs):
        return []

    def create(self, payload):  # pragma: no cover - must never run on a dry run
        raise AssertionError("dry run attempted a write")

    def count(self):
        return 0


class EmptyApp:
    def __getattr__(self, name):
        return EmptyEndpoint()


class EmptyNetBox:
    dcim = EmptyApp()
    ipam = EmptyApp()


@pytest.fixture
def empty_netbox(monkeypatch):
    import netbox_lab.client as client

    monkeypatch.setattr(client, "get_client", lambda: EmptyNetBox())
    return EmptyNetBox()


@pytest.mark.parametrize(
    "script", ["seed_dcim.py", "seed_ipam.py", "assign_vlans.py"]
)
def test_dry_run_survives_empty_netbox(script, empty_netbox, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [script, "--dry-run"])
    monkeypatch.setitem(
        sys.modules, "netbox_lab", __import__("netbox_lab")
    )
    import netbox_lab

    monkeypatch.setattr(netbox_lab, "get_client", lambda: EmptyNetBox(), raising=False)

    path = REPO / "python" / "scripts" / script
    runpy.run_path(str(path), run_name="__main__")

    out = capsys.readouterr().out
    assert "DRY RUN" in out
    assert "would create" in out or "would set" in out


def test_resolve_returns_pending_on_dry_run():
    obj = resolve(EmptyEndpoint(), "site hq-lab", dry_run=True, slug="hq-lab")
    assert isinstance(obj, Pending)
    assert obj.id == 0
    assert obj.name == "site hq-lab"
    # Unknown attributes answer None rather than raising.
    assert obj.primary_ip4 is None
    assert obj.cable is None


def test_resolve_exits_when_not_dry_run():
    with pytest.raises(SystemExit) as exc:
        resolve(EmptyEndpoint(), "site hq-lab", dry_run=False, slug="hq-lab")
    assert "site hq-lab" in str(exc.value)
