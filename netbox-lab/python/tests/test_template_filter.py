"""NetBox silently ignores filter parameters it does not recognise.

When that happens `filter(devicetype_id=...)` returns every interface template
in the database, and every device gets stamped with every other model's ports.
It happened for real: a 24-port access switch grew 25GbE uplinks belonging to
a core switch. These tests pin the client-side verification that catches it.
"""

import runpy
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))

SEED = REPO / "python" / "scripts" / "seed_dcim.py"
seed = runpy.run_path(str(SEED))
templates_for = seed["templates_for"]


class Ref:
    def __init__(self, id_):
        self.id = id_


class Template:
    def __init__(self, name, device_type_id):
        self.name = name
        self.device_type = Ref(device_type_id)


class DeviceType:
    def __init__(self, id_, slug):
        self.id = id_
        self.slug = slug


ACCESS = DeviceType(1, "aruba-cx-6300m-24")
CORE = DeviceType(2, "aruba-cx-8325-48")

ALL_TEMPLATES = [Template(f"1/1/{n}", 1) for n in range(1, 29)] + [
    Template(f"1/1/{n}", 2) for n in range(1, 49)
]


class IgnoringEndpoint:
    """Mimics NetBox dropping an unknown filter: returns everything."""

    def filter(self, **kwargs):
        return list(ALL_TEMPLATES)


class HonouringEndpoint:
    def filter(self, **kwargs):
        wanted = kwargs.get("devicetype_id")
        return [t for t in ALL_TEMPLATES if t.device_type.id == wanted]


class FakeNetBox:
    def __init__(self, endpoint):
        self.dcim = type("dcim", (), {"interface_templates": endpoint})()


def test_ignored_filter_does_not_leak_other_device_types(capsys):
    nb = FakeNetBox(IgnoringEndpoint())
    result = templates_for(nb, ACCESS)

    assert len(result) == 28, "access switch must not inherit the core's ports"
    assert all(t.device_type.id == ACCESS.id for t in result)
    assert "ignored the interface-template filter" in capsys.readouterr().out


def test_honoured_filter_passes_through_quietly(capsys):
    nb = FakeNetBox(HonouringEndpoint())
    result = templates_for(nb, CORE)

    assert len(result) == 48
    assert "ignored" not in capsys.readouterr().out


def test_each_type_gets_only_its_own_templates():
    nb = FakeNetBox(IgnoringEndpoint())
    access = {t.name for t in templates_for(nb, ACCESS)}
    core = {t.name for t in templates_for(nb, CORE)}

    # The access switch tops out at 1/1/28; the core goes to 1/1/48.
    assert "1/1/29" not in access
    assert "1/1/48" in core
    assert "1/1/48" not in access
