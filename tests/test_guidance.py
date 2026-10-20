"""What Facebook tells the configure chat and the web UI: only options its sections have."""

import dataclasses

from ai_marketplace_monitor.utils import is_sensitive_key

from aimm_facebook import FacebookItemConfig, FacebookMarketplace, FacebookMarketplaceConfig


def _options(config_class: type) -> set:
    return {f.name for f in dataclasses.fields(config_class)}


def test_the_form_fields_are_options_of_its_sections() -> None:
    # a field the section does not accept would be saved and make the config fail to load
    form = FacebookMarketplace.form_schema()
    keys = [f["key"] for f in form]
    assert {"username", "password", "search_city", "availability", "category", "sort_by"} <= set(
        keys
    )
    assert [key for key in keys if key not in _options(FacebookMarketplaceConfig)] == []
    assert all(f.get("secret") for f in form if is_sensitive_key(f["key"]))
    item_keys = [f["key"] for f in FacebookMarketplace.item_form_schema()]
    assert {"condition", "date_listed", "delivery_method"} <= set(item_keys)
    assert [key for key in item_keys if key not in _options(FacebookItemConfig)] == []


def test_the_choices_are_values_the_sections_accept() -> None:
    for field in FacebookMarketplace.form_schema():
        for choice in field.get("options", []):
            if not choice["value"]:
                continue
            value = choice["value"]
            if field["key"] == "date_listed":
                value = [int(value)]
            elif field["type"] == "checkboxes":
                value = [value]
            elif field["key"] == "search_region":
                continue
            FacebookItemConfig(name="x", search_phrases=["x"], **{field["key"]: value})


def test_option_help_is_about_its_options() -> None:
    help_ = FacebookMarketplace.option_help()
    assert set(help_) <= _options(FacebookMarketplaceConfig)
    assert all(isinstance(v, str) and v for v in help_.values())
    assert "find_location" in help_["search_city"]
    assert "${FACEBOOK_PASSWORD}" in help_["password"]


def test_the_guidance_does_not_change_between_calls() -> None:
    form = FacebookMarketplace.form_schema()
    form[0]["key"] = "changed"
    assert FacebookMarketplace.form_schema()[0]["key"] == "username"


def test_seller_ids_from_urls() -> None:
    seller_id = FacebookMarketplace.seller_id_from_url
    assert seller_id("https://www.facebook.com/marketplace/profile/61568279347481/") == (
        "61568279347481"
    )
    assert seller_id(" 571956381 ") == "571956381"
    assert seller_id("https://www.ebay.com/usr/someone") == ""


def test_listing_urls_and_ids() -> None:
    listing_id = FacebookMarketplace.listing_id
    assert (
        FacebookMarketplace.listing_url("123") == "https://www.facebook.com/marketplace/item/123/"
    )
    assert listing_id("https://www.facebook.com/marketplace/item/123/?ref=search") == "123"
    assert listing_id("m.facebook.com/marketplace/item/456") == "456"
    assert listing_id("789") == "789"
    assert listing_id("https://www.facebook.com.evil.example/marketplace/item/1/") == ""
    assert listing_id("https://www.ebay.com/itm/123456789012") == ""
    assert FacebookMarketplace.seller_url("9") == "https://www.facebook.com/marketplace/profile/9/"
