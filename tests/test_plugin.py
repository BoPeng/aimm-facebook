"""The plugin wiring: aimm finds Facebook through its entry point and reads what it packages."""

import sys
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from ai_marketplace_monitor.config import load_config_dicts, section_owners
from ai_marketplace_monitor.marketplaces import (
    ENTRY_POINT_GROUP,
    marketplace_type,
    supported_marketplaces,
)
from ai_marketplace_monitor.marketplaces.base import Marketplace
from aimm_browser import BrowserMarketplace, browser_view

import aimm_facebook
from aimm_facebook import FacebookMarketplace, ThreadedSharedBrowser
from aimm_facebook.guidance import BUILT_IN_REGIONS

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

PACKAGE = Path(aimm_facebook.__file__).parent
PLAYBOOKS = ["AGENT", "marketplace", "region", "router", "translation"]


# ------------------------------------------------------------------ the entry point


def test_the_entry_point_registers_facebook_marketplace() -> None:
    [entry] = [e for e in entry_points(group=ENTRY_POINT_GROUP) if e.name == "facebook"]
    assert entry.value == "aimm_facebook:FacebookMarketplace"
    assert entry.load() is FacebookMarketplace


def test_aimm_loads_the_plugin() -> None:
    assert supported_marketplaces["facebook"] is FacebookMarketplace
    assert "facebook" not in supported_marketplaces.errors
    assert issubclass(FacebookMarketplace, BrowserMarketplace)
    assert issubclass(FacebookMarketplace, Marketplace)
    assert FacebookMarketplace.market_type == "facebook"  # the entry point's name


def test_facebook_is_the_default_marketplace(monkeypatch: pytest.MonkeyPatch) -> None:
    assert FacebookMarketplace.is_default is True
    assert supported_marketplaces.default() == "facebook"
    assert marketplace_type("home", {}) == "facebook"  # a section of any name

    class OtherMarketplace(Marketplace):
        market_type = "other"

    # with another marketplace installed, a section that names no type is still Facebook's
    monkeypatch.setitem(supported_marketplaces, "other", OtherMarketplace)  # type: ignore[arg-type]
    assert supported_marketplaces.default() == "facebook"
    assert marketplace_type("home", {}) == "facebook"
    assert marketplace_type("other", {}) == "other"


def test_the_engine_makes_it_with_a_name_and_a_logger() -> None:
    """The engine calls cls(name, logger): the logger is not taken for a browser."""
    logger = object()
    m = FacebookMarketplace("home", logger)  # type: ignore[arg-type]
    assert (m.name, m.logger, m.browser, m.own_browser) == ("home", logger, None, False)


def test_its_resource_and_page() -> None:
    assert FacebookMarketplace.resources() == (ThreadedSharedBrowser,)
    assert FacebookMarketplace.web_pages() == (browser_view,)
    assert section_owners()["translation"] == [FacebookMarketplace]


# ------------------------------------------------------------------ the built-in sections


def test_system_config_is_packaged_with_the_regions_and_translations() -> None:
    path = FacebookMarketplace.system_config_path()
    assert path is not None and path.is_file()
    assert path.parent == PACKAGE and path.name == "system_config.toml"
    with open(path, "rb") as f:
        system = tomllib.load(f)
    assert set(system) == {"region", "translation"}
    assert set(system["region"]) == set(BUILT_IN_REGIONS)  # as the web UI lists them
    for name, region in system["region"].items():
        assert region["search_city"], name
        if "city_name" in region:
            assert len(region["city_name"]) == len(region["search_city"]), name
    assert {"es", "zh", "sv"} <= set(system["translation"])
    for name, translation in system["translation"].items():
        assert translation["locale"], name


def test_aimm_reads_the_built_in_sections_from_the_plugin() -> None:
    system, _ = load_config_dicts([])
    assert set(system["region"]) == set(BUILT_IN_REGIONS)
    assert {"es", "zh", "sv"} <= set(system["translation"])


# ------------------------------------------------------------------ the playbook addenda


@pytest.mark.parametrize("name", PLAYBOOKS)
def test_playbook_returns_the_packaged_addendum(name: str) -> None:
    path = PACKAGE / "playbooks" / f"{name}.md"
    assert path.is_file()
    text = FacebookMarketplace.playbook(name)
    assert text.startswith(path.read_text(encoding="utf-8")) and text.strip()


def test_the_translation_playbook_lists_the_labels() -> None:
    text = FacebookMarketplace.playbook("translation")
    assert '"Collection of Marketplace items"' in text and '"Seller reviews"' in text


def test_every_packaged_addendum_is_offered() -> None:
    assert sorted(p.stem for p in (PACKAGE / "playbooks").glob("*.md")) == sorted(PLAYBOOKS)


def test_no_addendum_for_other_playbooks() -> None:
    assert FacebookMarketplace.playbook("notification") == ""
    assert FacebookMarketplace.playbook("no-such-playbook") == ""
