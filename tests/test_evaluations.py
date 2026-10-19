"""A Facebook search records the listings it excludes in the evaluation history."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator, List
from unittest.mock import MagicMock, patch

import pytest
from ai_marketplace_monitor import evaluations
from ai_marketplace_monitor.evaluations import (
    EXCLUDED,
    EvaluationRecord,
    iter_evaluations,
)
from ai_marketplace_monitor.listing import Listing
from diskcache import Cache  # type: ignore

from aimm_facebook import (
    FacebookItemConfig,
    FacebookMarketplace,
    FacebookMarketplaceConfig,
)


@pytest.fixture
def eval_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Cache]:
    """A private cache that the recording hooks write to."""
    c = Cache(str(tmp_path / "cache"))
    monkeypatch.setattr(evaluations, "cache", c)
    yield c
    c.close()


def _listing(listing_id: str = "1", title: str = "Road bike", **kwargs: Any) -> Listing:
    values: dict[str, Any] = {
        "marketplace": "facebook",
        "name": "bike",
        "id": listing_id,
        "title": title,
        "image": "",
        "price": "$100",
        "post_url": f"https://www.facebook.com/marketplace/item/{listing_id}/?ref=search",
        "location": "Houston, TX",
        "seller": "Jane",
        "condition": "used_good",
        "description": "a fine bike",
    }
    values.update(kwargs)
    return Listing(**values)


def _all(c: Cache, **kwargs: Any) -> List[EvaluationRecord]:
    return list(iter_evaluations(local_cache=c, **kwargs))


# decisions must fall inside the history, so the tests count from now


def _marketplace(**kwargs: Any) -> FacebookMarketplace:
    kwargs.setdefault("search_city", ["houston"])
    mp = FacebookMarketplace(name="facebook", browser=MagicMock(), logger=None)
    mp.configure(FacebookMarketplaceConfig(name="facebook", **kwargs))
    return mp


def _item(**kwargs: Any) -> FacebookItemConfig:
    return FacebookItemConfig(name="bike", search_phrases=["bike"], **kwargs)


def test_search_records_excluded_listings(eval_cache: Cache) -> None:
    mp = _marketplace(seller_locations=["houston"])
    mp.page = MagicMock()
    mp.page.url = "https://www.facebook.com/marketplace/houston/search"
    far = _listing("1", location="Katy, TX")
    near = _listing("2")
    with (
        patch.object(mp, "goto_url"),
        patch("aimm_facebook.marketplace.FacebookSearchResultPage") as page_cls,
        patch("aimm_facebook.marketplace.time.sleep"),
        patch("aimm_facebook.marketplace.counter"),
        patch("ai_marketplace_monitor.marketplaces.base.counter"),
        patch.object(mp, "get_listing_details", return_value=(near, True)),
    ):
        page_cls.return_value.get_listings.return_value = [far, near]
        found = list(mp.search(_item()))
    assert [x.id for x in found] == ["2"]
    [record] = _all(eval_cache)
    assert (record.id, record.item, record.stage) == ("1", "bike", EXCLUDED)
    assert record.reason == "out of area: Katy, TX"
    assert record.rating is None
