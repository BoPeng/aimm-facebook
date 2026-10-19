"""Waiting for the Facebook login to finish."""

from __future__ import annotations

from typing import Any, Dict, Iterator, List

import pytest
from ai_marketplace_monitor.control import control

from aimm_facebook import (
    FacebookMarketplace,
    FacebookMarketplaceConfig,
)
from aimm_facebook import marketplace as facebook

LOGIN_URL = "https://www.facebook.com/login/device-based/regular/login/?login_attempt=1"


MARKETPLACE_URL = "https://www.facebook.com/marketplace/houston/"


class FakeContext:
    def __init__(self) -> None:
        self.logged_in = False

    def cookies(self, url: str) -> List[Dict[str, str]]:
        return [{"name": "c_user", "value": "1"}] if self.logged_in else [{"name": "datr"}]


class FakePage:
    """A page on which the user finishes logging in after ``polls_to_login`` checks."""

    def __init__(self, url: str = LOGIN_URL, polls_to_login: int = 3) -> None:
        self.url = url
        self.context = FakeContext()
        self.polls = 0
        self.polls_to_login = polls_to_login
        self.waiting_seen: List[bool] = []

    def wait_for_timeout(self, ms: float) -> None:
        self.polls += 1
        self.waiting_seen.append(control.waiting_for_login)
        if self.polls >= self.polls_to_login:
            self.url = MARKETPLACE_URL
            self.context.logged_in = True


@pytest.fixture(autouse=True)
def fresh_control() -> Iterator[None]:
    control.resume()
    control.consume_stop_request()
    control.waiting_for_login = False
    yield
    control.resume()
    control.consume_stop_request()
    control.waiting_for_login = False


def _marketplace(page: FakePage) -> FacebookMarketplace:
    marketplace = FacebookMarketplace("facebook", None)
    marketplace.config = FacebookMarketplaceConfig(
        name="facebook", username="user@example.com", password="test-password"
    )
    marketplace.page = page  # type: ignore[assignment]
    return marketplace


def test_wait_for_login_waits_until_facebook_has_logged_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(facebook, "LOGIN_REMINDER_EVERY", 0)  # remind on every check
    reminders: List[str] = []

    class Logger:
        def warning(self, message: str, **kwargs: Any) -> None:
            reminders.append(message)

        def info(self, message: str, **kwargs: Any) -> None:
            pass

    page = FakePage(polls_to_login=3)
    marketplace = _marketplace(page)
    marketplace.logger = Logger()  # type: ignore[assignment]
    marketplace.wait_for_login()
    assert page.polls == 3
    assert page.waiting_seen == [True, True, True]  # the web UI shows "waiting for login"
    assert control.waiting_for_login is False
    assert len(reminders) >= 2 and "CAPTCHA" in reminders[0]
    # the first message says where to log in; reminders add the two-factor tip
    assert "two-factor" not in reminders[0]
    assert "two-factor authentication" in reminders[1]


@pytest.mark.parametrize(
    "docker, where",
    [
        ("1", "Click Open browser in the web UI"),
        (None, "in the browser window aimm opened"),
    ],
)
def test_the_login_hint_says_where_to_finish_logging_in(
    monkeypatch: pytest.MonkeyPatch, docker: str | None, where: str
) -> None:
    if docker:
        monkeypatch.setenv("AIMM_DOCKER", docker)
    else:
        monkeypatch.delenv("AIMM_DOCKER", raising=False)
    hints: List[str] = []

    class HintPage(FakePage):
        def wait_for_timeout(self, ms: float) -> None:
            hints.append(control.status()["login_hint"])
            super().wait_for_timeout(ms)

    page = HintPage(polls_to_login=2)
    marketplace = _marketplace(page)
    marketplace.wait_for_login()
    assert where in hints[0] and "CAPTCHA" in hints[0]
    assert "two-factor" not in hints[0]  # only once the login takes long
    assert control.status()["login_hint"] == ""  # only while waiting


def test_a_logged_in_page_does_not_wait() -> None:
    page = FakePage(url=MARKETPLACE_URL)
    page.context.logged_in = True
    _marketplace(page).wait_for_login()
    assert page.polls == 0


@pytest.mark.parametrize(
    "url",
    [
        LOGIN_URL,
        "https://www.facebook.com/checkpoint/1501092823525282/",
        "https://www.facebook.com/two_step_verification/authentication/",
    ],
)
def test_the_cookie_alone_is_not_enough_on_a_login_page(url: str) -> None:
    page = FakePage(url=url)
    page.context.logged_in = True
    assert _marketplace(page).on_login_page()
    assert not _marketplace(page).logged_in()


def test_recover_login(monkeypatch: pytest.MonkeyPatch) -> None:
    # a page that failed for another reason is not retried
    assert _marketplace(FakePage(url=MARKETPLACE_URL)).recover_login() is False
    # redirected to the login page: wait for the login, then retry
    page = FakePage()
    assert _marketplace(page).recover_login() is True
    assert page.context.logged_in


def test_login_waits_for_the_login(monkeypatch: pytest.MonkeyPatch) -> None:
    waited: List[bool] = []
    marketplace = _marketplace(FakePage())
    monkeypatch.setattr(marketplace, "create_page", lambda swap_proxy: marketplace.page)
    monkeypatch.setattr(marketplace, "goto_url", lambda url: None)
    monkeypatch.setattr(marketplace, "wait_for_login", lambda: waited.append(True))
    monkeypatch.setattr(facebook.time, "sleep", lambda seconds: None)

    class Element:
        def type(self, text: str, delay: int) -> None:
            pass

    class Keyboard:
        def press(self, key: str) -> None:
            pass

    class Button:
        def is_visible(self) -> bool:
            return False

    page: Any = marketplace.page
    page.wait_for_selector = lambda selector: Element()
    page.keyboard = Keyboard()
    page.get_by_role = lambda role, name: Button()
    marketplace.browser = object()  # type: ignore[assignment]
    marketplace.login()
    assert waited == [True]


def test_listing_details_are_retried_after_the_login(monkeypatch: pytest.MonkeyPatch) -> None:
    class Details:
        def to_cache(self, post_url: str) -> None:
            pass

    details = Details()
    results: List[Any] = [None, details]  # the first attempt lands on the login page
    visited: List[str] = []
    page = FakePage()
    marketplace = _marketplace(page)
    monkeypatch.setattr(facebook.Listing, "from_cache", lambda post_url: None)
    monkeypatch.setattr(facebook, "parse_listing", lambda *args: results.pop(0))
    monkeypatch.setattr(marketplace, "goto_url", visited.append)
    url = "https://www.facebook.com/marketplace/item/1/"
    item_config: Any = type("Item", (), {"name": "ipad"})()
    assert marketplace.get_listing_details(url, item_config) == (details, False)
    assert visited == [url, url]


@pytest.mark.parametrize("missing", ["FACEBOOK_USERNAME", "FACEBOOK_PASSWORD"])
def test_a_marketplace_without_credentials_is_rejected(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    from ai_marketplace_monitor.config import Config

    monkeypatch.delenv(missing)
    sections = {
        "marketplace": {"facebook": {"search_city": "houston"}},
        "item": {"ipad": {"search_phrases": "ipad"}},
        "user": {"me": {"email": "me@example.com"}},
    }
    with pytest.raises(ValueError, match="searches only while logged in"):
        Config.from_dicts({}, sections)
    # a disabled marketplace does not search, and a config being written may be incomplete
    disabled = {**sections, "marketplace": {"facebook": {"search_city": "x", "enabled": False}}}
    Config.from_dicts({}, disabled)
    Config.from_dicts({}, sections, partial=True)


def test_login_wait_time_is_deprecated(monkeypatch: pytest.MonkeyPatch) -> None:
    warnings: List[str] = []

    class Logger:
        def warning(self, message: str, **kwargs: Any) -> None:
            warnings.append(message)

        def debug(self, message: str) -> None:
            pass

    marketplace = _marketplace(FakePage(url=MARKETPLACE_URL))
    marketplace.config.login_wait_time = 120
    marketplace.logger = Logger()  # type: ignore[assignment]
    monkeypatch.setattr(marketplace, "create_page", lambda swap_proxy: marketplace.page)
    monkeypatch.setattr(marketplace, "goto_url", lambda url: None)
    monkeypatch.setattr(marketplace, "wait_for_login", lambda: None)
    monkeypatch.setattr(facebook.time, "sleep", lambda seconds: None)
    page: Any = marketplace.page
    page.wait_for_selector = lambda selector: None
    page.keyboard = type("Keyboard", (), {"press": lambda self, key: None})()
    page.get_by_role = lambda role, name: type("B", (), {"is_visible": lambda self: False})()
    marketplace.browser = object()  # type: ignore[assignment]
    marketplace.login()
    assert any("login_wait_time is deprecated and ignored" in w for w in warnings)


def test_the_login_banner_adds_the_two_factor_tip_once_the_login_takes_long(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(facebook, "LOGIN_REMINDER_EVERY", 0)  # remind on every check
    hints: List[str] = []

    class HintPage(FakePage):
        def wait_for_timeout(self, ms: float) -> None:
            hints.append(control.status()["login_hint"])
            super().wait_for_timeout(ms)

    _marketplace(HintPage(polls_to_login=3)).wait_for_login()
    assert "two-factor" not in hints[0]
    assert "two-factor authentication" in hints[-1]
    assert control.status()["login_hint"] == ""
