"""The found-items CSV export links a listing without details by its Facebook URL."""

from __future__ import annotations

from ai_marketplace_monitor.listing import Listing
from ai_marketplace_monitor.utils import CacheType
from ai_marketplace_monitor.webui.found_export import build_found_rows
from diskcache import Cache  # type: ignore


def _listing(listing_id: str = "123", price: str = "$100") -> Listing:
    return Listing(
        marketplace="facebook",
        name="iphone",
        id=listing_id,
        title="iPhone 13",
        image="http://img/x.jpg",
        price=price,
        post_url=f"https://www.facebook.com/marketplace/item/{listing_id}/?ref=search",
        location="Houston, TX",
        seller="Jane Doe",
        condition="used_good",
        description="great phone",
    )


def _seed_notified(
    cache: Cache, listing: Listing, user: str = "me", date: str = "2026-07-16 10:00:00"
) -> None:
    cache.set(
        (CacheType.USER_NOTIFIED.value, listing.marketplace, listing.id, user),
        (date, listing.hash, listing.price),
        tag=CacheType.USER_NOTIFIED.value,
    )


def test_build_rows_missing_details_uses_fallback_url(temp_cache: Cache) -> None:
    listing = _listing()
    _seed_notified(temp_cache, listing)  # no LISTING_DETAILS, no rating

    rows = build_found_rows(temp_cache)
    assert len(rows) == 1
    assert rows[0]["title"] == ""
    assert rows[0]["rating"] == ""
    assert rows[0]["url"] == "https://www.facebook.com/marketplace/item/123/"
