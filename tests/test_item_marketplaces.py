"""An item searched in Facebook and in a marketplace without regions (#469)."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

import pytest
from ai_marketplace_monitor.config import Config
from ai_marketplace_monitor.marketplaces.base import ItemConfig, Marketplace, MarketplaceConfig


class HttpMarketplace(Marketplace):
    """A marketplace type with only the shared options (no availability, category, login)."""

    market_type = "http"
    config_class = MarketplaceConfig
    item_config_class = ItemConfig
    supports_regions = False

    @classmethod
    def get_config(cls, **kwargs: Any) -> Any:
        return cls.config_class(**kwargs)

    @classmethod
    def get_item_config(cls, **kwargs: Any) -> Any:
        return cls.item_config_class(**kwargs)


MIXED = """
[marketplace.facebook]
search_city = "houston"
username = "u"
password = "p"

[marketplace.other]
market_type = "http"
search_region = "usa"

[user.me]
pushbullet_token = "x"
"""


def test_regions_are_for_facebook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from ai_marketplace_monitor.marketplaces import supported_marketplaces

    monkeypatch.setitem(supported_marketplaces, "http", HttpMarketplace)  # type: ignore[arg-type]
    path = tmp_path / "config.toml"
    path.write_text(
        textwrap.dedent(
            MIXED + '[item.bike]\nsearch_phrases = "bike"\nmarketplace = "facebook"\n'
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"cannot use \[region\.\*\] sections"):
        Config([path])
