"""The Facebook session: searching as a visitor, a login made by hand, and keeping it."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any, Dict, List

import pytest

from aimm_facebook import (
    FacebookMarketplace,
    FacebookMarketplaceConfig,
)
from aimm_facebook import marketplace as facebook

STATE = {"cookies": [{"name": "c_user", "value": "1"}], "origins": []}


HOME = "https://www.facebook.com/"


LOGIN = "https://www.facebook.com/login/?next=https%3A%2F%2Fwww.facebook.com%2F"


class FakeContext:
    def __init__(self, cookies: List[str]) -> None:
        self.cookie_names = cookies
        self.value = "1"

    def cookies(self, url: str | None = None) -> List[Dict[str, str]]:
        return [{"name": name, "value": self.value} for name in self.cookie_names]

    def storage_state(self) -> Dict[str, Any]:
        return {"cookies": self.cookies(), "origins": []}


class FakePage:
    def __init__(self, cookies: List[str], url: str = "about:blank") -> None:
        self.context = FakeContext(cookies)
        self.url = url
        self.login_form = False

    def query_selector(self, selector: str) -> object | None:
        return object() if self.login_form and selector == 'input[name="pass"]' else None


class FakeBrowser:
    """Creates contexts; fails on a saved state if ``bad_state``, on any if ``broken``."""

    def __init__(self, bad_state: bool = False, broken: bool = False) -> None:
        self.bad_state = bad_state
        self.broken = broken
        self.states: List[Any] = []

    def new_context(self, proxy: Any = None, storage_state: Any = None) -> Any:
        self.states.append(storage_state)
        if self.broken:
            raise RuntimeError("browser has been closed")
        if storage_state is not None and self.bad_state:
            raise ValueError("invalid storage state")
        browser = self

        class Context:
            def new_page(self) -> str:
                return f"page {len(browser.states)}"

        return Context()


def _marketplace(logger: Any = None) -> FacebookMarketplace:
    marketplace = FacebookMarketplace("facebook", logger)
    marketplace.config = FacebookMarketplaceConfig(name="facebook")
    return marketplace


def _save(path: Path, state: Any = STATE) -> None:
    path.write_text(json.dumps({"storage_state": state}))


def test_the_session_is_saved_and_only_the_user_can_read_it(
    facebook_session_file: Path,
) -> None:
    marketplace = _marketplace()
    marketplace.page = FakePage(["c_user", "xs"])  # type: ignore[assignment]
    marketplace.save_session()
    saved = json.loads(facebook_session_file.read_text())
    assert [c["name"] for c in saved["storage_state"]["cookies"]] == ["c_user", "xs"]
    if os.name == "posix":
        assert stat.S_IMODE(facebook_session_file.stat().st_mode) == 0o600
    assert marketplace.saved_session() == saved["storage_state"]


def test_a_session_that_cannot_be_read_is_removed(facebook_session_file: Path) -> None:
    facebook_session_file.write_text("{not json")
    assert _marketplace().saved_session() is None
    assert not facebook_session_file.exists()
    assert _marketplace().saved_session() is None  # no saved session at all


def test_the_saved_session_is_loaded_into_the_browser(facebook_session_file: Path) -> None:
    _save(facebook_session_file)
    marketplace = _marketplace()
    browser = FakeBrowser()
    marketplace.browser = browser  # type: ignore[assignment]
    marketplace.create_page()
    assert browser.states == [STATE]


def test_a_session_the_browser_rejects_is_discarded(facebook_session_file: Path) -> None:
    _save(facebook_session_file)
    marketplace = _marketplace()
    browser = FakeBrowser(bad_state=True)
    marketplace.browser = browser  # type: ignore[assignment]
    assert marketplace.create_page() == "page 2"  # type: ignore[comparison-overlap]
    assert browser.states == [STATE, None]
    assert not facebook_session_file.exists()


def test_a_browser_failure_keeps_the_saved_session(facebook_session_file: Path) -> None:
    _save(facebook_session_file)
    marketplace = _marketplace()
    browser = FakeBrowser(broken=True)
    marketplace.browser = browser  # type: ignore[assignment]
    with pytest.raises(RuntimeError):
        marketplace.create_page()
    assert browser.states == [STATE, None]
    assert facebook_session_file.exists()


def test_saving_leaves_no_temporary_file(
    facebook_session_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marketplace = _marketplace()
    marketplace.page = FakePage(["c_user"])  # type: ignore[assignment]
    marketplace.save_session()
    assert [p.name for p in facebook_session_file.parent.iterdir()] == [facebook_session_file.name]

    def fail(*args: Any, **kwargs: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(facebook.json, "dump", fail)
    marketplace.save_session()  # logs the failure
    assert [p.name for p in facebook_session_file.parent.iterdir()] == [facebook_session_file.name]
    assert json.loads(facebook_session_file.read_text())["storage_state"]["cookies"]


class Logger:
    """Collects what is logged."""

    def __init__(self) -> None:
        self.messages: List[str] = []

    def _log(self, message: str, **kwargs: Any) -> None:
        self.messages.append(message)

    info = warning = debug = error = _log


def _visit(page: FakePage, logger: Logger | None = None) -> FacebookMarketplace:
    marketplace = _marketplace(logger)
    marketplace.page = page  # type: ignore[assignment]
    return marketplace


def test_aimm_opens_its_page_without_logging_in(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = Logger()
    marketplace = _marketplace(logger)
    page = FakePage([])
    monkeypatch.setattr(marketplace, "create_page", lambda swap_proxy: page)
    assert marketplace._ready() is page
    assert any("without logging in" in m and "pause aimm" in m for m in logger.messages)
    assert not hasattr(marketplace, "login")


def test_a_saved_session_is_used_for_the_search(monkeypatch: pytest.MonkeyPatch) -> None:
    logger = Logger()
    marketplace = _marketplace(logger)
    page = FakePage(["c_user"])
    monkeypatch.setattr(marketplace, "create_page", lambda swap_proxy: page)
    monkeypatch.setattr(marketplace, "save_session", lambda: pytest.fail("it is saved already"))
    assert marketplace._ready() is page
    assert any("saved session" in m for m in logger.messages)
    marketplace._ready()


def test_a_login_made_by_hand_is_saved_once(monkeypatch: pytest.MonkeyPatch) -> None:
    page = FakePage([], url="https://www.facebook.com/marketplace/houston/")
    marketplace = _visit(page)
    saved: List[bool] = []
    monkeypatch.setattr(marketplace, "save_session", lambda: saved.append(True))
    marketplace._ready()
    assert saved == []  # still a visitor
    page.context.cookie_names = ["c_user"]  # the user logged in on the browser view
    marketplace._ready()
    marketplace._ready()
    assert saved == [True]


def test_a_changed_login_is_saved_again(monkeypatch: pytest.MonkeyPatch) -> None:
    page = FakePage(["c_user", "xs"], url=HOME)
    marketplace = _visit(page)
    marketplace._saved_login = ("1", "1")  # what was saved or loaded
    saved: List[bool] = []
    monkeypatch.setattr(marketplace, "save_session", lambda: saved.append(True))
    marketplace._ready()
    assert saved == []  # unchanged
    page.context.value = "2"  # Facebook renewed the session, or another account logged in
    marketplace._ready()
    marketplace._ready()
    assert saved == [True]
    page.context.cookie_names = []  # logged out: nothing to save
    marketplace._ready()
    assert saved == [True]


def test_a_login_page_is_logged_with_how_to_log_in() -> None:
    logger = Logger()
    marketplace = _visit(FakePage([], url=LOGIN), logger)
    assert marketplace.warn_if_login_page() is True
    assert len(logger.messages) == 1
    assert "pause aimm" in logger.messages[0] and "facebook.com" in logger.messages[0]
    assert _visit(FakePage([], url=HOME)).warn_if_login_page() is False


def test_a_cookie_on_a_login_page_is_not_a_login() -> None:
    assert not _visit(FakePage(["c_user"], url=LOGIN)).logged_in()
    assert _visit(FakePage(["c_user"], url=HOME)).logged_in()
    assert not _visit(FakePage([], url=HOME)).logged_in()


def test_the_radius_is_set_only_after_a_login(monkeypatch: pytest.MonkeyPatch) -> None:
    class Results:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def get_listings(self) -> List[Any]:
            return []

    set_to: List[int] = []
    page = FakePage([], url=HOME)
    marketplace = _visit(page)
    monkeypatch.setattr(marketplace, "goto_url", lambda url: None)
    monkeypatch.setattr(
        marketplace, "set_search_radius", lambda radius: set_to.append(radius) or False
    )
    monkeypatch.setattr(facebook, "FacebookSearchResultPage", Results)
    search: Any = type("Search", (), {"url": HOME, "radius": 20})()
    marketplace._search(search)
    assert set_to == []  # a visitor has no account to save a radius on
    page.context.cookie_names = ["c_user"]
    marketplace._search(search)
    assert set_to == [20]


def test_a_config_with_a_username_or_password_is_refused(tmp_path: Path) -> None:
    from aimm_core.config import Config

    path = tmp_path / "config.toml"
    path.write_text(
        '[marketplace.facebook]\nsearch_city = "houston"\nusername = "me"\n'
        '[user]\n[item.bike]\nsearch_phrases = "bike"\n'
    )
    with pytest.raises(Exception, match="username"):
        Config([path])
