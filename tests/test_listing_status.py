"""Listing status from Facebook listing pages."""

import time
from typing import Any, Dict, List
from unittest.mock import MagicMock

import pytest
from ai_marketplace_monitor.evaluations import (
    AVAILABLE,
    NOTIFIED,
    PENDING,
    SOLD,
    EvaluationRecord,
)
from ai_marketplace_monitor.listing import Listing
from ai_marketplace_monitor.testing import FakeClock, MemoryStore

from aimm_facebook import Translator
from aimm_facebook import marketplace as fb


@pytest.mark.parametrize(
    ("title", "state", "rest"),
    [
        ("Sold  \u00a0· 2018 Honda accord EX Sedan 4D", SOLD, "2018 Honda accord EX Sedan 4D"),
        ("Sold  · 2018 Honda accord EX Sedan 4D", SOLD, "2018 Honda accord EX Sedan 4D"),
        ("Pending · iPad Air", PENDING, "iPad Air"),
        # the h1 text of a pending listing on Facebook (2004231520294090, October 2026)
        (
            "Pending\u00a0 · Oval solid wood frame mirror 43x30",
            PENDING,
            "Oval solid wood frame mirror 43x30",
        ),
        ("iPad Air", AVAILABLE, "iPad Air"),
        ("Sold out iPad case", AVAILABLE, "Sold out iPad case"),
    ],
)
def test_listing_state(title: str, state: str, rest: str) -> None:
    assert fb.listing_state(title) == (state, rest)


def test_listing_state_translated() -> None:
    translator = Translator(dictionary={"Sold": "Vendu"})
    assert fb.listing_state("Vendu · Vélo", translator) == (SOLD, "Vélo")


def _record(listing_id: str, stage: str = NOTIFIED) -> EvaluationRecord:
    return EvaluationRecord(
        time=time.time() - 60,
        item="bike",
        marketplace="facebook",
        id=listing_id,
        url=f"https://www.facebook.com/marketplace/item/{listing_id}/",
        title="Bike",
        price="$100",
        location="",
        seller="",
        condition="",
        stage=stage,
        rating=5,
        ai_comment="",
        reason="",
    )


def _page_listing(title: str, price: str) -> Listing:
    return Listing(
        marketplace="facebook",
        name="",
        id="",
        title=title,
        image="",
        price=price,
        post_url="",
        location="",
        seller="Jane",
        condition="",
        description="",
    )


def test_check_status_sets_what_each_page_shows(monkeypatch: pytest.MonkeyPatch) -> None:
    pages = {
        "https://www.facebook.com/marketplace/item/1/": _page_listing("Sold · Bike", "$100"),
        "https://www.facebook.com/marketplace/item/2/": _page_listing("Bike", "$80"),
        # 3: the page cannot be parsed
    }
    mp = _status_marketplace(monkeypatch, pages)
    visited: List[str] = []
    monkeypatch.setattr(mp, "goto_url", lambda url: visited.append(url))
    monkeypatch.setattr(fb.time, "sleep", lambda s: None)

    records = [_record(i) for i in ("1", "2", "3")]
    assert mp.check_status(records) == 2
    assert len(visited) == 3
    # the engine saves what the marketplace set on the records
    assert [r.state for r in records] == [SOLD, AVAILABLE, "unknown"]
    assert records[0].checked > 0 and records[2].checked == 0
    assert [r.price for r in records] == ["$100"] * 3  # the price is the search's


def test_check_status_dates_its_checks_by_the_store() -> None:
    memory = MemoryStore()
    memory.clock = FakeClock()
    store = memory.shared
    mp = fb.FacebookMarketplace("facebook", browser=MagicMock())
    mp.store = store
    mp.page = MagicMock()
    mp.goto_url = lambda url, attempt=0: None  # type: ignore[method-assign]
    record = _record("1")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(fb, "parse_listing", lambda *a, **k: _page_listing("Pending · Bike", "$1"))
        assert mp.check_status([record]) == 1
    assert (record.state, record.checked) == (PENDING, FakeClock().now)


def _status_marketplace(monkeypatch: pytest.MonkeyPatch, pages: Dict[str, Any]) -> Any:
    mp = fb.FacebookMarketplace(name="facebook", browser=MagicMock(), logger=None)
    mp.page = MagicMock()
    monkeypatch.setattr(mp, "goto_url", lambda url: None)
    monkeypatch.setattr(fb, "parse_listing", lambda page, url, *a, **k: pages.get(url))
    monkeypatch.setattr(mp, "recover_login", lambda: False)
    return mp


def test_check_status_paces_every_page_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    mp = _status_marketplace(monkeypatch, {})  # no page can be read
    sleeps: List[float] = []
    monkeypatch.setattr(fb.time, "sleep", lambda s: sleeps.append(s))
    assert mp.check_status([_record(i) for i in ("1", "2", "3")]) == 0
    assert sleeps == [fb.STATUS_CHECK_DELAY] * 2


def test_check_status_stops_when_aimm_stops(monkeypatch: pytest.MonkeyPatch) -> None:
    mp = _status_marketplace(monkeypatch, {})
    mp.stopping.set()
    visited: List[str] = []
    monkeypatch.setattr(mp, "goto_url", lambda url: visited.append(url))
    assert mp.check_status([_record("1")]) == 0
    assert visited == []


def test_check_status_without_a_browser_page_opens_nothing() -> None:
    mp = fb.FacebookMarketplace(name="facebook", browser=MagicMock(), logger=None)
    assert mp.check_status([_record("1")]) == 0
