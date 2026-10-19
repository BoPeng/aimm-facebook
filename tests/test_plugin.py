"""The plugin wiring: aimm finds Facebook through its entry point and reads what it packages."""

import sys
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from ai_marketplace_monitor.config import load_config_dicts
from ai_marketplace_monitor.configure.playbooks import BUNDLED_DIR, load_playbook
from ai_marketplace_monitor.marketplaces import (
    ENTRY_POINT_GROUP,
    default_market_type,
    marketplace_type,
    plugin_errors,
    supported_marketplaces,
)
from ai_marketplace_monitor.marketplaces.base import Marketplace

import aimm_facebook
from aimm_facebook import FacebookMarketplace
from aimm_facebook.webui_hooks import BUILT_IN_REGIONS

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
    assert "facebook" not in plugin_errors
    assert issubclass(FacebookMarketplace, Marketplace)
    assert FacebookMarketplace.market_type == "facebook"  # the entry point's name


def test_facebook_is_the_default_marketplace(monkeypatch: pytest.MonkeyPatch) -> None:
    assert FacebookMarketplace.is_default is True
    assert default_market_type() == "facebook"
    assert marketplace_type("home", {}) == "facebook"  # a section of any name

    class OtherMarketplace(Marketplace):
        market_type = "other"

    # with another marketplace installed, a section that names no type is still Facebook's
    monkeypatch.setitem(supported_marketplaces, "other", OtherMarketplace)  # type: ignore[arg-type]
    assert default_market_type() == "facebook"
    assert marketplace_type("home", {}) == "facebook"
    assert marketplace_type("other", {}) == "other"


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
    assert (BUNDLED_DIR / f"{name}.md").is_file()  # it adds to a playbook aimm has
    text = FacebookMarketplace.playbook(name)
    assert text == path.read_text(encoding="utf-8") and text.strip()


def test_every_packaged_addendum_is_offered() -> None:
    assert sorted(p.stem for p in (PACKAGE / "playbooks").glob("*.md")) == sorted(PLAYBOOKS)


def test_no_addendum_for_other_playbooks() -> None:
    assert FacebookMarketplace.playbook("notification") == ""
    assert FacebookMarketplace.playbook("no-such-playbook") == ""


@pytest.mark.parametrize("name", PLAYBOOKS)
def test_aimm_appends_the_addendum_to_its_playbook(name: str) -> None:
    playbook = load_playbook(name)
    assert ("Facebook Marketplace", FacebookMarketplace.playbook(name)) in playbook.addenda
    assert "## Facebook Marketplace" in playbook.text()
