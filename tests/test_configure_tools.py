"""facebook.options_from_url: the options of a pasted Marketplace URL, without Facebook."""

import textwrap
from pathlib import Path
from typing import Any

import pytest

from aimm_facebook import FacebookItemConfig, FacebookMarketplace
from aimm_facebook.search_url import options_from_url

from .helpers import marketplace


def _tool() -> Any:
    (tool,) = FacebookMarketplace.configure_tools("facebook")
    return tool


def test_the_marketplace_offers_one_tool_that_takes_a_url() -> None:
    tool = _tool()
    assert tool["name"] == "options_from_url"
    assert set(tool["args"]) == {"url"}
    assert not tool.get("confirm")


def test_a_search_url_becomes_item_options() -> None:
    url = (
        "https://www.facebook.com/marketplace/houston/search?minPrice=100&maxPrice=1%2C500"
        "&daysSinceListed=7&itemCondition=used_like_new%2Cused_good&deliveryMethod=local_pick_up"
        "&availability=in&sortBy=price_ascend&query=road%20bike&exact=false&radius=40"
    )
    result = _tool()["run"]({}, url=url)
    assert result["options"] == {
        "search_city": ["houston"],
        "search_phrases": ["road bike"],
        "min_price": 100,
        "max_price": 1500,
        "date_listed": [7],
        "condition": ["used_like_new", "used_good"],
        "delivery_method": ["local_pick_up"],
        "availability": ["in"],
        "sort_by": "price_ascend",
    }
    assert result["ignored"] == {"exact": "false", "radius": "40"}
    assert any("radius" in note for note in result["notes"])
    # the options are what an item section accepts
    options = {k: v for k, v in result["options"].items() if k != "search_city"}
    FacebookItemConfig(name="bike", **options)


def test_the_options_are_those_of_the_url_aimm_searches() -> None:
    item = FacebookItemConfig(
        name="sofa",
        search_phrases=["leather sofa"],
        max_price="800",
        condition=["new"],
        date_listed=[1],
        delivery_method=["shipping"],
        availability=["out"],
        category="homegoods",
        sort_by="new",
    )
    mp = marketplace(search_city=["111979382146893"])
    (page,) = mp.search_pages(item)
    options = options_from_url(page.url)["options"]
    assert options == {
        "search_city": ["111979382146893"],
        "search_phrases": ["leather sofa"],
        "max_price": 800,
        "condition": ["new"],
        "date_listed": [1],
        "delivery_method": ["shipping"],
        "availability": ["out"],
        "category": "homegoods",
        "sort_by": "new",
    }


@pytest.mark.parametrize(
    ("text", "city", "category"),
    [
        ("see https://www.facebook.com/marketplace/nyc/vehicles?query=civic.", "nyc", "vehicles"),
        ("m.facebook.com/marketplace/bogota/search/?query=iphone", "bogota", None),
        ("https://www.facebook.com/marketplace/category/electronics", None, "electronics"),
        ("https://www.facebook.com/marketplace/search?query=bike&category=toys", None, "toys"),
    ],
)
def test_the_location_and_category_of_a_url(text: str, city: str, category: str) -> None:
    result = options_from_url(text)
    assert result["options"].get("search_city") == ([city] if city else None)
    assert result["options"].get("category") == category
    if city is None:
        assert any("find_location" in note for note in result["notes"])


def test_values_aimm_does_not_know_are_left_out() -> None:
    result = options_from_url(
        "https://www.facebook.com/marketplace/houston/search?query=x&itemCondition=broken"
        "&daysSinceListed=3&sortBy=oldest&deliveryMethod=drone"
    )
    assert result["options"] == {"search_city": ["houston"], "search_phrases": ["x"]}
    assert set(result["ignored"]) == {
        "itemCondition",
        "daysSinceListed",
        "sortBy",
        "deliveryMethod",
    }


@pytest.mark.parametrize(
    "text",
    [
        "houston",
        "https://www.example.com/marketplace/houston/search?query=x",
        "https://www.facebook.com/groups/123",
        "https://www.facebook.com/marketplace/item/1234567890/",
    ],
)
def test_text_without_a_search_url_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        options_from_url(text)


def test_the_playbooks_name_the_tool() -> None:
    assert "facebook.options_from_url" in FacebookMarketplace.playbook("marketplace")
    assert "facebook.options_from_url" in FacebookMarketplace.playbook("item")


async def test_the_configure_chat_runs_options_from_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure = pytest.importorskip("aimm_configure")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("AIMM_HOME", str(tmp_path / ".ai-marketplace-monitor"))
    path = tmp_path / "config.toml"
    path.write_text(
        textwrap.dedent(
            """\
            [marketplace.facebook]
            username = "${FACEBOOK_USERNAME}"
            password = "${FACEBOOK_PASSWORD}"
            search_city = "houston"
            """
        ),
        encoding="utf-8",
    )
    tools = configure.ConfigTools(path)
    assert "facebook.options_from_url" in tools.plugin_tools
    result = await tools.call(
        "facebook.options_from_url",
        {"url": "https://www.facebook.com/marketplace/austin/search?query=kayak&maxPrice=400"},
    )
    assert result["tool"] == "facebook.options_from_url"
    assert result["options"] == {
        "search_city": ["austin"],
        "search_phrases": ["kayak"],
        "max_price": 400,
    }
    error = await tools.call("facebook.options_from_url", {"url": "houston"})
    assert "no Facebook Marketplace URL" in error["error"]
