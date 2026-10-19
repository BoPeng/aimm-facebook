"""Facebook needs the browser, and is the type of a section of any name (#470)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterator, Tuple

import pytest
from ai_marketplace_monitor import config as aimm_config
from ai_marketplace_monitor import monitor as mon
from ai_marketplace_monitor.config import marketplace_type
from ai_marketplace_monitor.control import control

from aimm_facebook import FacebookMarketplace


class HttpMarketplace:
    """A marketplace searched over HTTP, without a browser."""

    needs_browser = False
    market_type = "httpmarket"

    def __init__(self, name: str = "", browser: Any = None, *args: Any) -> None:
        self.name = name
        self.browser = browser
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True

    def set_browser(self, browser: Any) -> None:
        self.browser = browser

    def configure(self, config: Any, translator: Any = None) -> None:
        self.config = config


@pytest.fixture(autouse=True)
def fresh_control() -> Iterator[None]:
    control.browser_running = False
    control.browser_requested.clear()
    yield
    control.browser_running = False
    control.browser_requested.clear()


def _monitor(
    monkeypatch: pytest.MonkeyPatch, marketplaces: Dict[str, Tuple[str, bool | None]]
) -> mon.MarketplaceMonitor:
    """A monitor whose config has these marketplaces (name: (market_type, enabled))."""
    monkeypatch.setitem(aimm_config.supported_marketplaces, "httpmarket", HttpMarketplace)  # type: ignore[arg-type]
    monitor = mon.MarketplaceMonitor.__new__(mon.MarketplaceMonitor)
    monitor.config = SimpleNamespace(  # type: ignore[assignment]
        marketplace={
            name: SimpleNamespace(
                name=name, market_type=market_type, enabled=enabled, language=None
            )
            for name, (market_type, enabled) in marketplaces.items()
        },
        item={},
        item_targets={},
        user={},
    )
    monitor.browser = None
    monkeypatch.setattr(mon.MarketplaceMonitor, "active_marketplaces", {})
    monitor.logger = None
    return monitor


def test_facebook_needs_the_browser() -> None:
    assert FacebookMarketplace.needs_browser


@pytest.mark.parametrize(
    "marketplaces, needed",
    [
        ({"facebook": ("facebook", None)}, True),
        ({"mymarket": ("facebook", None)}, True),  # any section name
        ({"facebook": ("facebook", True), "httpmarket": ("httpmarket", None)}, True),
        ({"facebook": ("facebook", False), "httpmarket": ("httpmarket", None)}, False),  # disabled
        ({"httpmarket": ("httpmarket", None)}, False),
        ({}, False),
    ],
)
def test_the_browser_is_needed_only_for_a_marketplace_that_searches_with_it(
    monkeypatch: pytest.MonkeyPatch,
    marketplaces: Dict[str, Tuple[str, bool | None]],
    needed: bool,
) -> None:
    assert _monitor(monkeypatch, marketplaces)._browser_needed() is needed


@pytest.mark.parametrize(
    "name, section, expected",
    [
        ("facebook", {}, "facebook"),
        ("mymarket", {}, "facebook"),  # section names are free
        ("mymarket", {"market_type": "facebook"}, "facebook"),
        ("mymarket", {"market_type": "Facebook"}, "facebook"),
        ("httpmarket", {}, "httpmarket"),  # named after a supported marketplace
        ("httpmarket", {"market_type": "facebook"}, "facebook"),  # market_type comes first
    ],
)
def test_the_type_of_a_marketplace_section(
    monkeypatch: pytest.MonkeyPatch, name: str, section: Dict[str, Any], expected: str
) -> None:
    monkeypatch.setitem(aimm_config.supported_marketplaces, "httpmarket", HttpMarketplace)  # type: ignore[arg-type]
    assert marketplace_type(name, section) == expected


def test_a_section_with_any_name_is_searched(tmp_path: Path) -> None:
    """[marketplace.mymarket] is a Facebook marketplace, found by its type, not its name."""
    from ai_marketplace_monitor.config import Config
    from ai_marketplace_monitor.marketplaces import marketplace_class

    config_file = tmp_path / "config.toml"
    config_file.write_text(
        '[marketplace.mymarket]\nsearch_city = "houston"\n'
        '[item.bike]\nsearch_phrases = "road bike"\n'
        '[user.me]\npushbullet_token = "x"\n',
        encoding="utf-8",
    )
    config = Config([config_file])
    assert config.marketplace["mymarket"].market_type == "facebook"
    assert marketplace_class(config.marketplace["mymarket"]) is FacebookMarketplace
    assert config.item["bike"].marketplace == "mymarket"


def test_the_normalizer_keeps_a_market_type_that_matters(monkeypatch: pytest.MonkeyPatch) -> None:
    from ai_marketplace_monitor.normalize.compact import _drop_explicit_defaults

    monkeypatch.setitem(aimm_config.supported_marketplaces, "httpmarket", HttpMarketplace)  # type: ignore[arg-type]
    cfg = {
        "marketplace": {
            "mymarket": {"market_type": "facebook"},
            "httpmarket": {"market_type": "facebook"},  # without it, the section is httpmarket
        }
    }
    _drop_explicit_defaults(cfg, {})
    assert cfg["marketplace"] == {"mymarket": {}, "httpmarket": {"market_type": "facebook"}}


def test_a_facebook_marketplace_can_have_any_section_name() -> None:
    from aimm_facebook import FacebookMarketplace

    assert FacebookMarketplace("mymarket", None).name == "mymarket"
    assert FacebookMarketplace("mymarket", None, None, None).name == "mymarket"
