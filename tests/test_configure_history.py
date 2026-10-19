"""The configure chat finds a listing by its Facebook URL."""

from ai_marketplace_monitor.configure.history import listing_id


def test_listing_id_from_url_or_id() -> None:
    assert listing_id("123") == "123"
    assert listing_id(" https://www.facebook.com/marketplace/item/456/?ref=x ") == "456"
    assert listing_id("facebook.com/marketplace/item/456") == "456"
    assert listing_id("https://m.facebook.com/marketplace/item/456/") == "456"
    assert listing_id("https://www.facebook.com/marketplace/profile/789/") == ""
    assert listing_id("https://example.com/marketplace/item/101/") == ""
    assert listing_id("https://www.facebook.com.evil.com/marketplace/item/101/") == ""
    assert listing_id("https://www.facebook.com/marketplace/item/101/photos/") == ""
    assert listing_id("ftp://www.facebook.com/marketplace/item/101/") == ""
    assert listing_id("gopro") == ""
