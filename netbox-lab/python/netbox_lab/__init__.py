"""Shared helpers for talking to the lab's NetBox instance.

`client` is imported lazily so that pure helpers in `util` stay importable
(and unit-testable) without pynetbox installed.
"""

from typing import Any

from .util import (
    Pending,
    expand_ports,
    natural_key,
    resolve,
    slugify,
    srl_interface,
)

__all__ = [
    "Pending",
    "expand_ports",
    "get_client",
    "load_lab",
    "natural_key",
    "resolve",
    "slugify",
    "srl_interface",
]


def __getattr__(name: str) -> Any:
    if name in {"get_client", "load_lab"}:
        from . import client

        return getattr(client, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
