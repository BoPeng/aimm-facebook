"""Facebook marketplaces for tests: a fake browser, logged in, and the engine's search loop."""

from __future__ import annotations

from typing import Any, List
from unittest.mock import MagicMock

from ai_marketplace_monitor.listing import Listing

from aimm_facebook import FacebookItemConfig, FacebookMarketplace, FacebookMarketplaceConfig


def marketplace(page: Any = None, logged_in: bool = True, **config: Any) -> FacebookMarketplace:
    """A configured Facebook marketplace with a page of a fake browser, logged in."""
    mp = FacebookMarketplace("facebook", browser=MagicMock())
    mp.configure(FacebookMarketplaceConfig(name="facebook", **config))
    mp.page = MagicMock() if page is None else page
    mp.logged_in = lambda: logged_in  # type: ignore[method-assign]
    return mp


def search(mp: FacebookMarketplace, item: FacebookItemConfig) -> List[Listing]:
    """Search an item as the engine does: each of its search pages in turn."""
    mp.prepare_search()
    return [listing for page in mp.search_pages(item) for listing in mp.read_search_page(page)]
