"""Facebook sections in aimm's config: the starter config, credentials and built-in sections."""

import sys
from pathlib import Path

import pytest
from ai_marketplace_monitor.config import Config, load_config_dicts

from aimm_facebook import FacebookMarketplace, FacebookMarketplaceConfig

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


def test_load_config_dicts_merges_user_files(tmp_path: Path) -> None:
    first = tmp_path / "a.toml"
    first.write_text('[marketplace.facebook]\nsearch_city = "houston"\n[user]\n')
    second = tmp_path / "b.toml"
    second.write_text('[item.bike]\nsearch_phrases = "bike"\n')
    system, user = load_config_dicts([first, second])
    assert "region" in system
    assert set(user) == {"marketplace", "user", "item"}
    assert "bike" in Config.from_dicts(system, user).item


def test_the_starter_config_is_a_working_config(tmp_path: Path) -> None:
    starter = FacebookMarketplace.starter_config()
    assert tomllib.loads(starter) == {"marketplace": {"facebook": {"search_city": "houston"}}}
    path = tmp_path / "config.toml"
    path.write_text(starter + '[user]\n[item.bike]\nsearch_phrases = "bike"\n')
    facebook = Config([path]).marketplace["facebook"]
    assert isinstance(facebook, FacebookMarketplaceConfig)
    # the credentials come from the environment (conftest sets them)
    assert (facebook.username, facebook.password) == ("test-user@example.com", "test-password")


def test_credentials_can_name_their_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MY_FB_USER", "me@example.com")
    path = tmp_path / "config.toml"
    path.write_text(
        '[marketplace.facebook]\nsearch_city = "houston"\nusername = "${MY_FB_USER}"\n'
        '[user]\n[item.bike]\nsearch_phrases = "bike"\n'
    )
    assert Config([path]).marketplace["facebook"].username == "me@example.com"  # type: ignore[attr-defined]


def test_the_built_in_regions_are_facebook_codes(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[marketplace.facebook]\nsearch_region = "usa"\n[user]\n'
        '[item.bike]\nsearch_phrases = "bike"\n'
    )
    facebook = Config([path]).marketplace["facebook"]
    assert facebook.search_city is not None and facebook.search_city[:2] == ["portland", "la"]
    assert facebook.radius is not None and set(facebook.radius) == {500}
