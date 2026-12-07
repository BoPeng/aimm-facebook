"""Facebook's own search filters: their values, and how a section checks them."""

from typing import Any

import pytest

from aimm_facebook import (
    SORT_BY_PARAM,
    Availability,
    Category,
    Condition,
    DateListed,
    DeliveryMethod,
    FacebookItemConfig,
    FacebookMarketplaceConfig,
    SortBy,
)


def _item(**kwargs: Any) -> FacebookItemConfig:
    return FacebookItemConfig(name="bike", search_phrases=["bike"], **kwargs)


def test_the_values_are_the_ones_facebook_urls_take() -> None:
    assert [x.value for x in Condition] == ["new", "used_like_new", "used_good", "used_fair"]
    assert [x.value for x in DateListed] == [0, 1, 7, 30]
    assert [x.value for x in DeliveryMethod] == ["local_pick_up", "shipping", "all"]
    assert [x.value for x in Availability] == ["all", "in", "out"]
    assert "propertyrentals" in [x.value for x in Category]
    assert set(SORT_BY_PARAM) == {x.value for x in SortBy} - {"suggested"}


def test_a_condition_is_one_or_a_list() -> None:
    assert _item(condition="new").condition == ["new"]
    assert _item(condition=["new", "used_good"]).condition == ["new", "used_good"]
    with pytest.raises(ValueError, match="condition must be one or more of"):
        _item(condition=["broken"])


@pytest.mark.parametrize(
    "value, expected",
    [
        (7, [7]),
        ("30", [30]),
        ("Last 24 hours", [1]),
        ("all", [0]),
        ([1, "last 7 days"], [1, 7]),
    ],
)
def test_date_listed_takes_days_or_facebooks_labels(value: Any, expected: list) -> None:
    assert _item(date_listed=value).date_listed == expected


@pytest.mark.parametrize("value", [3, "yesterday", [1, 7, 30], True, [None]])
def test_date_listed_rejects_other_values(value: Any) -> None:
    with pytest.raises(ValueError, match="date_listed must"):
        _item(date_listed=value)


def test_delivery_method_and_availability_take_one_or_two_values() -> None:
    assert _item(delivery_method="shipping").delivery_method == ["shipping"]
    assert _item(availability=["in", "all"]).availability == ["in", "all"]
    with pytest.raises(ValueError, match="delivery_method"):
        _item(delivery_method="drone")
    with pytest.raises(ValueError, match="delivery_method"):
        _item(delivery_method=["shipping", "all", "local_pick_up"])
    with pytest.raises(ValueError, match="availability"):
        _item(availability=["in", "out", "all"])


def test_category_and_sort_by_are_one_value() -> None:
    assert _item(category="electronics", sort_by="price_ascend").category == "electronics"
    with pytest.raises(ValueError, match="category must be one of"):
        _item(category="cars")
    with pytest.raises(ValueError, match="sort_by must be one of"):
        _item(sort_by="cheapest")


def test_the_marketplace_section_has_them_too() -> None:
    config = FacebookMarketplaceConfig(name="facebook", condition="new", date_listed=1)  # type: ignore[arg-type]
    assert (config.condition, config.date_listed) == (["new"], [1])
