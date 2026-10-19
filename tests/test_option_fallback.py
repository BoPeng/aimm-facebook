"""Pin how item options fall back to marketplace options in the Facebook search URLs."""

from typing import Any, List
from unittest.mock import MagicMock, patch

import pytest

from aimm_facebook import (
    FacebookItemConfig,
    FacebookMarketplace,
    FacebookMarketplaceConfig,
)


def _market(**kwargs: Any) -> FacebookMarketplaceConfig:
    kwargs.setdefault("search_city", ["houston"])
    return FacebookMarketplaceConfig(name="facebook", **kwargs)


def _item(**kwargs: Any) -> FacebookItemConfig:
    return FacebookItemConfig(name="bike", search_phrases=["bike"], **kwargs)


def _search_urls(
    item: FacebookItemConfig, market: FacebookMarketplaceConfig, radii: List[int] | None = None
) -> List[str]:
    """The search URLs, and in ``radii`` the radius set before each search."""
    mp = FacebookMarketplace(name="facebook", browser=MagicMock(), logger=None)
    mp.configure(market)
    mp.page = MagicMock()
    mp.page.url = "https://www.facebook.com/marketplace/houston/search"  # not a login page
    urls: List[str] = []
    radii = [] if radii is None else radii
    # ruff targets py39, so no parenthesized context managers
    with (
        patch.object(mp, "goto_url", side_effect=urls.append),
        patch.object(mp, "set_search_radius", side_effect=radii.append),
        patch("aimm_facebook.marketplace.FacebookSearchResultPage") as page_cls,
        patch("aimm_facebook.marketplace.time.sleep"),
        patch("aimm_facebook.marketplace.counter"),
        patch("ai_marketplace_monitor.marketplaces.base.counter"),
    ):
        page_cls.return_value.get_listings.return_value = []
        list(mp.search(item))
    return urls


@pytest.mark.parametrize(
    ("key", "item_value", "market_value", "fragment"),
    [
        ("condition", None, ["new"], "itemCondition=new"),
        ("condition", ["used_good"], ["new"], "itemCondition=used_good"),
        ("condition", [], ["new"], "itemCondition=new"),
        ("date_listed", None, [7], "daysSinceListed=7"),
        ("date_listed", [1], [7], "daysSinceListed=1"),
        ("date_listed", [], [7], "daysSinceListed=7"),
        ("delivery_method", None, ["shipping"], "deliveryMethod=shipping"),
        ("delivery_method", [], ["shipping"], "deliveryMethod=shipping"),
        ("availability", None, ["out"], "availability=out"),
        ("availability", [], ["out"], "availability=out"),
        ("sort_by", None, "new", "sortBy=creation_time_descend"),
        ("max_price", None, "300", "maxPrice=300"),
        ("max_price", "200", "300", "maxPrice=200"),
        ("min_price", None, "100", "minPrice=100"),
        ("category", None, "electronics", "category=electronics"),
    ],
)
def test_search_url_option_fallback(
    key: str, item_value: Any, market_value: Any, fragment: str
) -> None:
    item = _item(**({key: item_value} if item_value is not None else {}))
    url = _search_urls(item, _market(**{key: market_value}))[0]
    assert fragment in url


def test_search_city_empty_item_list_falls_back_to_marketplace() -> None:
    url = _search_urls(_item(search_city=[]), _market(search_city=["houston"]))[0]
    assert url.startswith("https://www.facebook.com/marketplace/houston/search?")


def test_search_city_item_overrides_marketplace() -> None:
    url = _search_urls(_item(search_city=["dallas"]), _market(search_city=["houston"]))[0]
    assert url.startswith("https://www.facebook.com/marketplace/dallas/search?")


def test_radius_empty_item_list_falls_back_to_marketplace() -> None:
    radii: List[int] = []
    _search_urls(
        _item(search_city=[], radius=[]), _market(search_city=["houston"], radius=[50]), radii
    )
    assert radii == [50]


def test_radius_from_marketplace_when_item_unset() -> None:
    radii: List[int] = []
    url = _search_urls(_item(), _market(search_city=["houston"], radius=[50]), radii)[0]
    assert radii == [50] and "radius=" not in url  # Facebook ignores it in the URL
