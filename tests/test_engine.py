"""Facebook through aimm's engine: a tenant's search, in a fake shared Chromium.

The engine calls the marketplace in whichever worker thread is free; every use of the browser
(its launch, the login, the pages, its close) must happen on the browser's own thread.
"""

from __future__ import annotations

import atexit
import threading
from pathlib import Path
from typing import Any, Dict, Iterator, List
from unittest.mock import MagicMock

import pytest
from aimm_browser import SharedBrowser
from aimm_browser import shared_browser as shared
from aimm_core.engine import Engine, EngineOptions, MemorySource
from aimm_core.engine.pipeline import check_status
from aimm_core.evaluations import NOTIFIED, SOLD, iter_evaluations
from aimm_core.listing import Listing
from aimm_core.testing import DemoAI, DemoChannel, MemoryStore, install_demo_providers

from aimm_facebook import FacebookMarketplace
from aimm_facebook import marketplace as facebook

FAST: Dict[str, Any] = {
    "poll_interval": 0,
    "notify_settle": 0.005,
    "retry_delay": 0.005,
    "idle_wait": 0.02,
}
BASE: Dict[str, Any] = {
    "marketplace": {"facebook": {"search_city": "houston"}},
    "ai": {"demo": {}},
    "notification": {"phone": {"type": "demo", "demo_token": "t"}},
}
TENANT = {
    "item": {"bike": {"search_phrases": "road bike", "max_price": 300}},
    "user": {"demo_chat": "alice"},
}


def _listing(listing_id: str, title: str, description: str = "") -> Listing:
    return Listing(
        marketplace="facebook",
        name="",
        id=listing_id,
        title=title,
        image="",
        price="$200",
        post_url=f"https://www.facebook.com/marketplace/item/{listing_id}/?ref=search",
        location="Houston, TX",
        seller="",
        condition="",
        description=description,
    )


class FakeChromium:
    """Playwright's chromium: writes the port it chose to the profile, as Chromium does."""

    def __init__(self, threads: List[str]) -> None:
        self.threads = threads
        self.context = MagicMock(spec=["pages", "add_cookies", "new_page", "close", "cookies"])
        self.context.pages = []
        self.context.close.side_effect = lambda: threads.append("close")

    def launch_persistent_context(self, profile: str, **kwargs: Any) -> Any:
        self.threads.append("launch")
        Path(profile, shared.DEVTOOLS_PORT_FILE).write_text("4323\n/x\n")
        return self.context


@pytest.fixture
def fake_facebook(monkeypatch: pytest.MonkeyPatch) -> Iterator[Dict[str, Any]]:
    """A fake Chromium, Facebook pages that show two bikes, and the threads that used them."""
    install_demo_providers(monkeypatch)
    used: List[str] = []
    seen: Dict[str, Any] = {"used": used, "threads": set(), "titles": {}}

    def on_this_thread(what: str) -> None:
        used.append(what)
        seen["threads"].add(threading.get_ident())

    chromium = FakeChromium(used)
    playwright = MagicMock(chromium=chromium)
    playwright.stop.side_effect = lambda: on_this_thread("stop")
    chromium.context.close.side_effect = lambda: on_this_thread("close")

    def start_playwright(self: SharedBrowser) -> Any:
        on_this_thread("start")
        return playwright

    create_page = FacebookMarketplace.create_page

    def open_page(self: FacebookMarketplace, *args: Any, **kwargs: Any) -> Any:
        on_this_thread("open")
        return create_page(self, *args, **kwargs)

    def results(page: Any, translator: Any, logger: Any) -> Any:
        on_this_thread("search")
        return MagicMock(
            get_listings=lambda: [_listing("1", "Road bike"), _listing("2", "Trek road bike")]
        )

    def details(page: Any, url: str, *args: Any) -> Listing:
        on_this_thread("listing")
        listing_id = FacebookMarketplace.listing_id(url)
        title = seen["titles"].get(
            listing_id, "Trek road bike" if listing_id == "2" else "Road bike"
        )
        listing = _listing(listing_id, title, "A fine bike")
        listing.seller_parsed = True
        return listing

    monkeypatch.setattr(SharedBrowser, "_start_playwright", start_playwright)
    monkeypatch.setattr(FacebookMarketplace, "create_page", open_page)
    monkeypatch.setattr(FacebookMarketplace, "logged_in", lambda self: True)
    monkeypatch.setattr(facebook, "FacebookSearchResultPage", results)
    monkeypatch.setattr(facebook, "parse_listing", details)
    for delay in ("search_page_delay", "listing_page_delay", "profile_page_delay"):
        monkeypatch.setattr(FacebookMarketplace, delay, 0)
    monkeypatch.setattr(facebook, "STATUS_CHECK_DELAY", 0)
    yield seen
    atexit.unregister(shared._unpublish)


def engine_of(tenant: Dict[str, Any]) -> Engine:
    source = MemorySource(BASE)
    source.set("alice", tenant)
    return Engine(source, EngineOptions(**FAST), store=MemoryStore())


async def test_a_tenant_searches_facebook_in_the_shared_browser(
    fake_facebook: Dict[str, Any]
) -> None:
    engine = engine_of(TENANT)
    await engine.start()
    await engine.drain()
    assert engine.errors == {}
    # Chromium was launched once, whether aimm-browser launches it at start or at the first
    # page (the login), and before anything was searched; one search, two listings
    used = fake_facebook["used"]
    assert used.count("launch") == 1 and "open" in used
    assert used.index("launch") < used.index("search")
    assert (
        fake_facebook["used"].count("search") == 1 and fake_facebook["used"].count("listing") == 2
    )
    # rated by the AI, decided, and sent to the tenant's user
    [ai] = engine.instances(DemoAI)
    assert len(ai.requests) == 2
    tenant = engine.tenants["alice"]
    assert {r.stage for r in iter_evaluations(tenant.store)} == {NOTIFIED}
    assert [to for to, _ in DemoChannel.sent_to] == ["alice"]
    # the details are kept in the shared area
    [marketplace] = engine.instances(FacebookMarketplace)
    details = Listing.from_cache("https://www.facebook.com/marketplace/item/1/", marketplace.store)
    assert details is not None and details.description == "A fine bike"

    # a listing whose page says it sold is marked sold
    fake_facebook["titles"]["2"] = "Sold · Trek road bike"
    assert await check_status(engine, tenant) == 2
    states = {r.id: r.state for r in iter_evaluations(tenant.store)}
    assert states["2"] == SOLD and states["1"] != SOLD

    await engine.stop()
    assert fake_facebook["used"][-2:] == ["close", "stop"]
    # one thread did it all: the browser's own
    [thread] = fake_facebook["threads"]
    assert thread != threading.get_ident()


def test_the_browser_thread_runs_what_it_is_given() -> None:
    resource = SharedBrowser()
    here = threading.get_ident()
    there = resource.run(threading.get_ident)
    assert there != here
    # a call from the browser's thread runs at once, not behind itself
    assert resource.run(lambda: resource.run(threading.get_ident)) == there
    resource.stop()  # never launched: nothing to close
    assert resource.stopping.is_set()


def test_a_marketplace_with_its_own_browser_uses_it_here() -> None:
    m = FacebookMarketplace("facebook", browser=MagicMock())
    assert m.own_browser and m.in_browser(threading.get_ident) == threading.get_ident()
