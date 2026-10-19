"""Helpers shared by config loading and normalization tests."""

import json
import sys
import textwrap
from typing import Any, Dict

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from ai_marketplace_monitor.config import load_system_config


def parse(text: str) -> Dict[str, Any]:
    return tomllib.loads(textwrap.dedent(text))


def system_cfg() -> Dict[str, Any]:
    """The built-in sections of the installed marketplaces (Facebook's regions and translations)."""
    return load_system_config()


def dumps(cfg: Dict[str, Any]) -> str:
    """Order-sensitive serialization (plain dict == ignores key order)."""
    return json.dumps(cfg, default=str)
