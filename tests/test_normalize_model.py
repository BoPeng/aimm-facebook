"""The normalizer knows Facebook's own options."""

from ai_marketplace_monitor.normalize.model import (
    option_facts,
)


def test_common_options_include_facebook_and_generic_options() -> None:
    common = option_facts().common_options
    assert {"notify", "ai", "search_region", "sort_by", "seller_locations"} <= set(common)
    assert {"availability", "category"} <= set(common)  # Facebook's own
    assert "search_phrases" not in common
    assert "username" not in common
