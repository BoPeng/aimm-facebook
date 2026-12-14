"""The Facebook search pages of an item, as the engine reads them."""

from __future__ import annotations

from typing import Any, Dict, List
from unittest.mock import MagicMock

import pytest
from aimm_core.marketplaces.base import SearchPage

from aimm_facebook import FacebookItemConfig, FacebookMarketplace, FacebookMarketplaceConfig
from aimm_facebook import marketplace as facebook


def test_search_pages_are_the_cities_times_the_phrases() -> None:
    mp = FacebookMarketplace(name="facebook", browser=MagicMock(), logger=None)
    mp.configure(
        FacebookMarketplaceConfig(
            name="facebook",
            search_city=["houston", "dallas"],
            city_name=["Houston", "Dallas"],
            radius=[40, 20],
            max_price="300",
        )
    )
    item = FacebookItemConfig(name="ipad", search_phrases=["ipad", "ipad air"])
    pages = mp.search_pages(item)
    assert [(p.city_name, p.phrase, p.radius) for p in pages] == [
        ("Houston", "ipad", 40),
        ("Houston", "ipad air", 40),
        ("Dallas", "ipad", 20),
        ("Dallas", "ipad air", 20),
    ]
    assert pages[1].url == (
        "https://www.facebook.com/marketplace/houston/search?query=ipad%20air&maxPrice=300"
    )
    assert item.searched_count == 0  # only a search counts


def test_a_search_keeps_its_radius_until_it_has_read_the_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another search in this process waits: it cannot change the radius before the reload."""
    import threading
    import time

    monkeypatch.setattr(
        facebook, "FacebookSearchResultPage", lambda *a, **k: MagicMock(get_listings=lambda: [])
    )
    account: Dict[str, Any] = {"radius": 1}  # the radius saved on the Facebook account
    loads: List[tuple] = []
    updating = threading.Event()

    def marketplace(who: str) -> FacebookMarketplace:
        mp = FacebookMarketplace(name="facebook", browser=MagicMock(), logger=None)
        mp.config = FacebookMarketplaceConfig(name="facebook")
        mp.page = MagicMock()
        mp.logged_in = lambda: True  # type: ignore[method-assign]

        def set_search_radius(radius: int) -> bool:
            account["radius"] = radius
            if who == "monitor":
                updating.set()
                time.sleep(0.3)  # the chat's search tries to start meanwhile
            return True

        monkeypatch.setattr(mp, "goto_url", lambda url: loads.append((who, account["radius"])))
        monkeypatch.setattr(mp, "set_search_radius", set_search_radius)
        monkeypatch.setattr(mp, "warn_if_login_page", lambda: False)
        return mp

    def search(who: str, radius: int) -> None:
        marketplace(who).read_search_page(
            SearchPage(city="houston", city_name=None, radius=radius, phrase="ipad", url="u")
        )

    monitor = threading.Thread(target=search, args=("monitor", 40))
    monitor.start()
    assert updating.wait(5)
    chat = threading.Thread(target=search, args=("chat", 10))
    chat.start()
    monitor.join()
    chat.join()
    # each search reloads with its own radius
    assert loads == [("monitor", 1), ("monitor", 40), ("chat", 40), ("chat", 10)]
