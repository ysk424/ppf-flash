# SPDX-License-Identifier: MIT
"""Loader for `defaults.toml`.

The numbers live in the TOML file and nowhere else. This module only reads them
and hands out plain Python values, so there is exactly one place to change a
default and one place to look when the solver disagrees with us.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

_PATH = Path(__file__).with_name("defaults.toml")
_cache: dict | None = None


def all() -> dict:
    """The whole defaults table, loaded once per Blender session."""
    global _cache
    if _cache is None:
        with _PATH.open("rb") as fh:
            _cache = tomllib.load(fh)
    return _cache


def get(section: str, key: str):
    """One value, by section and key. Raises if either is missing — a typo here
    must fail loudly rather than silently substitute a plausible number."""
    return all()[section][key]


def reload() -> dict:
    """Drop the cache. Only useful while developing the extension."""
    global _cache
    _cache = None
    return all()
