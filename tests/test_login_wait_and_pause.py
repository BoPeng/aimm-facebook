"""Waiting for the Facebook login to finish: with a hint, and for a bounded time."""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from aimm_facebook import FacebookMarketplace, FacebookMarketplaceConfig, NotLoggedInError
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

    def wait_for_timeout(self, ms: float) -> None:
        self.polls += 1
        if self.polls >= self.polls_to_login:
            self.url = MARKETPLACE_URL
            self.context.logged_in = True


class Logger:
    """Collects the warnings."""

    def __init__(self) -> None:
        self.warnings: List[str] = []

    def warning(self, message: str, **kwargs: Any) -> None:
        self.warnings.append(message)

    def info(self, message: str, **kwargs: Any) -> None:
        pass

    def debug(self, message: str, **kwargs: Any) -> None:
        pass

    def error(self, message: str, **kwargs: Any) -> None:
        pass


def _marketplace(page: FakePage) -> FacebookMarketplace:
    marketplace = FacebookMarketplace("facebook")
    marketplace.config = FacebookMarketplaceConfig(
        name="facebook", username="user@example.com", password="test-password"
    )
    marketplace.page = page  # type: ignore[assignment]
    return marketplace


def test_wait_for_login_waits_until_facebook_has_logged_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(facebook, "LOGIN_REMINDER_EVERY", 0)  # remind on every check
    page = FakePage(polls_to_login=3)
    marketplace = _marketplace(page)
    logger = Logger()
    marketplace.logger = logger  # type: ignore[assignment]
    marketplace.wait_for_login()
    assert page.polls == 3
    reminders = logger.warnings
    assert len(reminders) >= 2 and "CAPTCHA" in reminders[0]
    # the first message says where to log in; reminders add the two-factor tip
    assert "two-factor" not in reminders[0]
    assert "two-factor authentication" in reminders[1]


@pytest.mark.parametrize(
    "docker, where",
    [
        ("1", "Complete it on the Browser page of aimm's web UI (/browser)"),
        (None, "in the browser window aimm opened, or on the Browser page"),
    ],
)
def test_the_login_hint_says_where_to_finish_logging_in(
    monkeypatch: pytest.MonkeyPatch, docker: str | None, where: str
) -> None:
    if docker:
        monkeypatch.setenv("AIMM_DOCKER", docker)
    else:
        monkeypatch.delenv("AIMM_DOCKER", raising=False)
    marketplace = _marketplace(FakePage(polls_to_login=2))
    logger = Logger()
    marketplace.logger = logger  # type: ignore[assignment]
    marketplace.wait_for_login()
    assert len(logger.warnings) == 1
    assert where in logger.warnings[0] and "CAPTCHA" in logger.warnings[0]
    assert "waits 30 minutes" in logger.warnings[0]
    assert "two-factor" not in logger.warnings[0]  # only once the login takes long


def test_the_wait_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(facebook, "LOGIN_WAIT_LIMIT", 0)
    page = FakePage(polls_to_login=1000)
    with pytest.raises(NotLoggedInError, match="did not finish"):
        _marketplace(page).wait_for_login()
    assert page.polls <= 1


def test_the_wait_ends_when_aimm_stops() -> None:
    page = FakePage(polls_to_login=1000)
    marketplace = _marketplace(page)

    class StoppingPage(FakePage):
        def wait_for_timeout(self, ms: float) -> None:
            super().wait_for_timeout(ms)
            marketplace.stop()  # the engine stops while aimm waits

    marketplace.page = StoppingPage(polls_to_login=1000)  # type: ignore[assignment]
    with pytest.raises(NotLoggedInError, match="stopped"):
        marketplace.wait_for_login()


def test_a_passive_marketplace_never_waits() -> None:
    marketplace = _marketplace(FakePage())
    marketplace.passive = True
    with pytest.raises(NotLoggedInError, match="not logged in"):
        marketplace.wait_for_login()
    with pytest.raises(NotLoggedInError):
        marketplace.login()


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
        def to_cache(self, post_url: str, store: Any) -> None:
            pass

    details = Details()
    results: List[Any] = [None, details]  # the first attempt lands on the login page
    visited: List[str] = []
    page = FakePage(url=MARKETPLACE_URL)
    page.context.logged_in = True
    marketplace = _marketplace(page)

    def goto_url(url: str) -> None:
        if not visited:  # Facebook logged aimm out: the listing lands on the login page
            page.url, page.context.logged_in, page.polls = LOGIN_URL, False, 0
        visited.append(url)

    monkeypatch.setattr(facebook.Listing, "from_cache", lambda post_url, store: None)
    monkeypatch.setattr(facebook, "parse_listing", lambda *args: results.pop(0))
    monkeypatch.setattr(marketplace, "goto_url", goto_url)
    url = "https://www.facebook.com/marketplace/item/1/"
    item_config: Any = type("Item", (), {"name": "ipad"})()
    assert marketplace.get_listing_details(url, item_config) == (details, False)
    assert visited == [url, url]


@pytest.mark.parametrize("missing", ["FACEBOOK_USERNAME", "FACEBOOK_PASSWORD"])
def test_a_marketplace_needs_no_credentials(monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    """Without them the user logs in by hand, in aimm's browser, when the login is needed."""
    from aimm_core.config import Config

    monkeypatch.delenv(missing)
    sections = {
        "marketplace": {"facebook": {"search_city": "houston"}},
        "item": {"ipad": {"search_phrases": "ipad"}},
        "user": {},
    }
    Config.from_dicts({}, sections)


@pytest.mark.parametrize(
    "username, password, typed, says",
    [
        (None, None, [], "enter your username and password yourself"),
        ("user@example.com", None, ["user@example.com"], "enter your password yourself"),
        ("user@example.com", "pw", ["user@example.com", "pw"], "aimm entered your username"),
    ],
)
def test_the_login_enters_what_it_has_and_asks_for_the_rest(
    monkeypatch: pytest.MonkeyPatch,
    username: str | None,
    password: str | None,
    typed: List[str],
    says: str,
) -> None:
    # the config reads the environment for what is not given (tests/conftest.py sets it)
    monkeypatch.delenv("FACEBOOK_USERNAME")
    monkeypatch.delenv("FACEBOOK_PASSWORD")
    marketplace = _marketplace(FakePage())
    marketplace.config = FacebookMarketplaceConfig(
        name="facebook", username=username, password=password
    )
    monkeypatch.setattr(marketplace, "create_page", lambda swap_proxy: marketplace.page)
    monkeypatch.setattr(marketplace, "goto_url", lambda url: None)
    monkeypatch.setattr(facebook.time, "sleep", lambda seconds: None)
    submitted: List[str] = []

    class Element:
        def type(self, text: str, delay: int) -> None:
            typed_here.append(text)

    typed_here: List[str] = []

    class Keyboard:
        def press(self, key: str) -> None:
            submitted.append(key)

    class Button:
        def is_visible(self) -> bool:
            return False

    page: Any = marketplace.page
    page.wait_for_selector = lambda selector: Element()
    page.keyboard = Keyboard()
    page.get_by_role = lambda role, name: Button()
    marketplace.browser = object()  # type: ignore[assignment]
    logger = Logger()
    marketplace.logger = logger  # type: ignore[assignment]
    marketplace.login()
    assert typed_here == typed
    # the form is submitted only when aimm has both; the user submits it otherwise
    assert submitted == (["Enter"] if username and password else [])
    # and the user is told where to log in, and what is left to them
    assert says in logger.warnings[0]


def test_the_reminder_adds_the_two_factor_tip_once_the_login_takes_long(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(facebook, "LOGIN_REMINDER_EVERY", 0)  # remind on every check
    marketplace = _marketplace(FakePage(polls_to_login=3))
    logger = Logger()
    marketplace.logger = logger  # type: ignore[assignment]
    marketplace.wait_for_login()
    assert "two-factor" not in logger.warnings[0]
    assert "two-factor authentication" in logger.warnings[-1]
