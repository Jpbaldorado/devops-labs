"""The containerlab topology and NetBox's source of truth must not drift.

Two files describe the same network: data/lab.yml (what NetBox is seeded
from) and containerlab/netbox-lab.clab.yml (what actually runs). If they
disagree, Ansible drives the wrong ports and the failure looks like a device
problem rather than a data problem. Compare them directly instead.
"""

import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "python"))

from netbox_lab.util import srl_interface

LAB = yaml.safe_load((REPO / "data" / "lab.yml").read_text(encoding="utf-8"))
CLAB = yaml.safe_load(
    (REPO / "containerlab" / "netbox-lab.clab.yml").read_text(encoding="utf-8")
)

NODES = CLAB["topology"]["nodes"]
LINKS = CLAB["topology"]["links"]


def test_every_device_has_a_node():
    devices = {d["name"] for d in LAB["devices"]}
    assert devices == set(NODES), "lab.yml devices and clab nodes disagree"


def test_management_addresses_match():
    for device in LAB["devices"]:
        expected = device["mgmt_ip"].split("/")[0]
        actual = NODES[device["name"]]["mgmt-ipv4"]
        assert actual == expected, f"{device['name']} mgmt IP drifted"


def test_management_subnet_covers_the_devices():
    subnet = CLAB["mgmt"]["ipv4-subnet"]
    mgmt_prefix = next(
        p["prefix"] for p in LAB["prefixes"] if p.get("role") == "management"
    )
    assert subnet == mgmt_prefix


def test_cabling_matches():
    expected = set()
    for cable in LAB["cables"]:
        a = f"{cable['a']['device']}:{srl_interface(cable['a']['interface'])}"
        b = f"{cable['b']['device']}:{srl_interface(cable['b']['interface'])}"
        expected.add(frozenset({a, b}))

    actual = {frozenset(link["endpoints"]) for link in LINKS}
    assert actual == expected, "clab links and lab.yml cables disagree"


def test_srl_interface_translation():
    assert srl_interface("1/1/25") == "e1-25"
    assert srl_interface("1/1/1") == "e1-1"
    assert srl_interface("1/2/48") == "e2-48"


def test_srl_interface_rejects_unexpected_names():
    import pytest

    for bad in ["eth0", "1/1", "1/1/1/1"]:
        with pytest.raises(ValueError):
            srl_interface(bad)
