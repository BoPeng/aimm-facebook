"""Facebook is the type of a section that names none, whatever its name."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pytest
from ai_marketplace_monitor.config import Config
from ai_marketplace_monitor.marketplaces import (
    marketplace_class,
    marketplace_type,
    supported_marketplaces,
)
from ai_marketplace_monitor.marketplaces.base import Marketplace

from aimm_facebook import FacebookMarketplace


class HttpMarketplace(Marketplace):
    """A marketplace searched over HTTP, without a browser."""

    market_type = "httpmarket"


def test_facebook_needs_the_browser() -> None:
    assert FacebookMarketplace.needs_browser


@pytest.mark.parametrize(
    "name, section, expected",
    [
        ("facebook", {}, "facebook"),
        ("mymarket", {}, "facebook"),  # section names are free
        ("mymarket", {"market_type": "facebook"}, "facebook"),
        ("mymarket", {"market_type": "Facebook"}, "facebook"),
        ("httpmarket", {}, "httpmarket"),  # named after an installed marketplace
        ("httpmarket", {"market_type": "facebook"}, "facebook"),  # market_type comes first
    ],
)
def test_the_type_of_a_marketplace_section(
    monkeypatch: pytest.MonkeyPatch, name: str, section: Dict[str, Any], expected: str
) -> None:
    monkeypatch.setitem(supported_marketplaces, "httpmarket", HttpMarketplace)  # type: ignore[arg-type]
    assert marketplace_type(name, section) == expected


def test_a_section_with_any_name_is_searched(tmp_path: Path) -> None:
    """[marketplace.mymarket] is a Facebook marketplace, found by its type, not its name."""
    config_file = tmp_path / "config.toml"
    config_file.write_text(
        '[marketplace.mymarket]\nsearch_city = "houston"\n'
        '[item.bike]\nsearch_phrases = "road bike"\n'
        "[user]\n",
        encoding="utf-8",
    )
    config = Config([config_file])
    assert config.marketplace["mymarket"].market_type == "facebook"
    assert marketplace_class(config.marketplace["mymarket"]) is FacebookMarketplace
    assert config.item["bike"].marketplace == "mymarket"
    assert FacebookMarketplace("mymarket").name == "mymarket"
