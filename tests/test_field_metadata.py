"""Field facts declared as dataclass metadata on the Facebook config classes."""

import pytest
from aimm_core.marketplaces.base import (
    Fallback,
    location_keys,
    option_fallbacks,
    site_fallbacks,
)

from aimm_facebook import (
    FacebookItemConfig,
    FacebookMarketplaceConfig,
)

# how each option of an item falls back to its marketplace's
EXPECTED_FALLBACK = {
    "ai": Fallback.NOT_NONE,
    "notify": Fallback.NOT_NONE,
    "exclude_sellers": Fallback.NOT_NONE,
    "seller_locations": Fallback.NOT_NONE,
    "seller_min_rating": Fallback.NOT_NONE,
    "prompt": Fallback.NOT_NONE,
    "extra_prompt": Fallback.NOT_NONE,
    "rating_prompt": Fallback.NOT_NONE,
    "search_city": Fallback.TRUTHY,
    "city_name": Fallback.TRUTHY,
    "radius": Fallback.TRUTHY,
    "currency": Fallback.TRUTHY,
    "search_interval": Fallback.TRUTHY,
    "max_search_interval": Fallback.TRUTHY,
    "start_at": Fallback.TRUTHY,
    "max_price": Fallback.TRUTHY,
    "min_price": Fallback.TRUTHY,
    "rating": Fallback.TRUTHY,
    "availability": Fallback.TRUTHY,
    "condition": Fallback.TRUTHY,
    "date_listed": Fallback.TRUTHY,
    "delivery_method": Fallback.TRUTHY,
    "category": Fallback.TRUTHY,
    "sort_by": Fallback.TRUTHY,
}


@pytest.mark.parametrize("cls", [FacebookItemConfig, FacebookMarketplaceConfig])
def test_option_fallbacks_match_previous_table(cls: type) -> None:
    assert option_fallbacks(cls) == EXPECTED_FALLBACK


def test_site_fallbacks() -> None:
    assert site_fallbacks(FacebookItemConfig) == {
        ("ai_prompt", "min_price"): Fallback.ITEM_ONLY,
        ("ai_prompt", "max_price"): Fallback.ITEM_ONLY,
    }


def test_location_keys() -> None:
    assert set(location_keys(FacebookItemConfig)) == {
        "search_region",
        "search_city",
        "city_name",
        "radius",
        "currency",
    }
