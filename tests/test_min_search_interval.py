"""A host can set a floor on how often a search reaches Facebook
(AIMM_FACEBOOK_MIN_SEARCH_INTERVAL)."""

from typing import Any, List

import pytest
from aimm_core.listing import Listing
from aimm_core.marketplaces.base import SearchPage
from aimm_core.testing import FakeClock, MemoryStore

from aimm_facebook import FacebookMarketplace

from .helpers import marketplace

VARIABLE = "AIMM_FACEBOOK_MIN_SEARCH_INTERVAL"
LISTING = Listing(
    marketplace="facebook",
    name="",
    id="1",
    title="bike",
    image="",
    price="$10",
    post_url="https://www.facebook.com/marketplace/item/1/",
    location="Houston, TX",
    seller="",
    condition="",
    description="",
)


def _page(radius: int = 20) -> SearchPage:
    return SearchPage(
        city="houston",
        city_name="Houston",
        radius=radius,
        phrase="bike",
        url="https://www.facebook.com/marketplace/houston/search?query=bike",
    )


def _searching() -> tuple:
    mp: FacebookMarketplace = marketplace()
    store = MemoryStore()
    store.clock = FakeClock()
    mp.store = store.shared
    opened: List[Any] = []

    def read(search: SearchPage) -> List[Listing]:
        opened.append(search)
        return [LISTING]

    mp._read_search_page = read  # type: ignore[method-assign]
    mp.in_browser = lambda fn, *args: fn(*args)  # type: ignore[method-assign]
    return mp, store.clock, opened


def test_every_search_reaches_facebook_without_a_floor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VARIABLE, raising=False)
    mp, _, opened = _searching()
    mp.read_search_page(_page())
    mp.read_search_page(_page())
    assert len(opened) == 2


def test_a_search_within_the_floor_gets_the_last_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "30m")
    mp, clock, opened = _searching()
    assert mp.read_search_page(_page()) == [LISTING]
    clock.advance(29 * 60)
    assert mp.read_search_page(_page()) == [LISTING]
    assert len(opened) == 1
    clock.advance(2 * 60)
    mp.read_search_page(_page())
    assert len(opened) == 2


def test_another_radius_is_another_search(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "30m")
    mp, _, opened = _searching()
    mp.read_search_page(_page(20))
    mp.read_search_page(_page(50))
    assert len(opened) == 2


def test_a_failed_search_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "1800")
    mp, _, opened = _searching()

    def fail(search: SearchPage) -> List[Listing]:
        opened.append(search)
        raise OSError("page did not load")

    mp._read_search_page = fail  # type: ignore[method-assign]
    with pytest.raises(OSError):
        mp.read_search_page(_page())
    assert mp.read_search_page(_page()) == []
    assert len(opened) == 1


def test_a_floor_that_is_not_a_time_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "often")
    mp, _, opened = _searching()
    with pytest.raises(ValueError, match=VARIABLE):
        mp.read_search_page(_page())
    assert opened == []
