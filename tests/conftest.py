"""Fixtures for all tests: nothing reaches Facebook, the user's session or their monitor."""

from pathlib import Path
from typing import Any, Callable, List

import pytest
from aimm_browser import shared_browser

from aimm_facebook import marketplace as facebook

# the pytest-playwright fixtures that launch a browser
BROWSER_FIXTURES = {"playwright", "browser", "context", "page", "new_context", "open_saved"}
HERE = Path(__file__).parent


def _chromium_missing() -> str:
    """Why the pages cannot be rendered in Playwright's Chromium here, or "" if they can."""
    try:
        import pytest_playwright  # type: ignore  # noqa: F401
    except ImportError:
        return "pytest-playwright is not installed"
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            executable = Path(p.chromium.executable_path)
    except Exception as e:
        return f"Playwright cannot start: {e}"
    if not executable.exists():
        return f"Chromium is not installed (playwright install chromium): {executable}"
    return ""


def pytest_collection_modifyitems(config: pytest.Config, items: List[pytest.Item]) -> None:
    """Skip the tests that render pages in Chromium when it (or pytest-playwright) is missing."""

    def fixtures(item: pytest.Item) -> set:
        # a parameter of the test (e.g. one named ``browser``) is not the fixture
        params = getattr(getattr(item, "callspec", None), "params", {})
        return set(getattr(item, "fixturenames", ())) - set(params)

    needs_browser = [item for item in items if BROWSER_FIXTURES & fixtures(item)]
    if not needs_browser:
        return
    reason = _chromium_missing()
    if reason:
        for item in needs_browser:
            item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture
def open_saved(new_context: Any) -> Callable[[str], Any]:
    """Open a saved Facebook page of tests/ in Chromium, offline: no request leaves the file."""

    def open_page(filename: str) -> Any:
        context = new_context(java_script_enabled=False)
        context.route(
            "**/*",
            lambda route: (
                route.continue_() if route.request.url.startswith("file:") else route.abort()
            ),
        )
        page = context.new_page()
        page.goto(f"file://{HERE / filename}")
        page.wait_for_load_state("domcontentloaded")
        return page

    return open_page


@pytest.fixture(autouse=True)
def facebook_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Aimm requires Facebook credentials; test configs read these unless they set their own."""
    monkeypatch.setenv("FACEBOOK_USERNAME", "test-user@example.com")
    monkeypatch.setenv("FACEBOOK_PASSWORD", "test-password")


@pytest.fixture(autouse=True)
def facebook_session_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Tests never read or overwrite the user's saved Facebook session."""
    path = tmp_path / "facebook-session.json"
    monkeypatch.setattr(facebook, "SESSION_FILE", path)
    return path


@pytest.fixture(autouse=True)
def browser_endpoint_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Tests never read or replace the endpoint of the user's running monitor."""
    path = tmp_path / "browser-endpoint.json"
    monkeypatch.setattr(shared_browser, "ENDPOINT_FILE", path)
    monkeypatch.setattr(shared_browser, "_endpoint", None)
    return path


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test talks to Facebook: requests' sessions refuse to send anything."""
    import requests

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("a test tried to reach the network")

    monkeypatch.setattr(requests.Session, "request", refuse)
