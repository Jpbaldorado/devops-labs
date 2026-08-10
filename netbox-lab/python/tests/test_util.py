import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from netbox_lab.util import expand_ports, slugify


def test_single_port():
    assert expand_ports("1/1/25") == ["1/1/25"]


def test_range():
    assert expand_ports("1/1/1-1/1/4") == ["1/1/1", "1/1/2", "1/1/3", "1/1/4"]


def test_mixed_list():
    assert expand_ports("1/1/1-1/1/2, 1/1/48") == ["1/1/1", "1/1/2", "1/1/48"]


def test_flat_range():
    assert expand_ports("1-3") == ["1", "2", "3"]


def test_mismatched_prefix_rejected():
    with pytest.raises(ValueError):
        expand_ports("1/1/1-1/2/4")


def test_backwards_range_rejected():
    with pytest.raises(ValueError):
        expand_ports("1/1/10-1/1/2")


@pytest.mark.parametrize(
    "value,expected",
    [
        ("HQ Lab", "hq-lab"),
        ("Aruba CX 6300M 24-port", "aruba-cx-6300m-24-port"),
        ("  Core Switch  ", "core-switch"),
    ],
)
def test_slugify(value, expected):
    assert slugify(value) == expected
