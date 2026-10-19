"""The web UI's Facebook forms offer only options a Facebook section accepts."""

import dataclasses

from ai_marketplace_monitor.webui.form_schemas import form_schemas, item_form, marketplace_form

from aimm_facebook import FacebookItemConfig, FacebookMarketplace, FacebookMarketplaceConfig


def _options(config_class: type) -> set:
    return {f.name for f in dataclasses.fields(config_class)}


def test_facebook_form_fields_are_options_of_its_section() -> None:
    # a field the section does not accept would be saved and make the config fail to load
    keys = [f["key"] for f in marketplace_form(FacebookMarketplace)]
    assert {"username", "password", "search_city", "availability", "category"} <= set(keys)
    assert [key for key in keys if key not in _options(FacebookMarketplaceConfig)] == []
    item_keys = [f["key"] for f in item_form(FacebookMarketplace)]
    assert item_keys
    assert [key for key in item_keys if key not in _options(FacebookItemConfig)] == []


def test_the_served_schemas_have_facebook_as_the_default() -> None:
    data = form_schemas()
    assert data["default"] == "facebook"
    facebook = data["marketplaces"]["facebook"]
    assert facebook["label"] == "Facebook Marketplace" and facebook["default"] is True
