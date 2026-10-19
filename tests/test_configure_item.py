"""The item toolkit: field guides, the item's marketplace, checking, and a session with both."""

from dataclasses import fields
from pathlib import Path
from typing import Any, Dict

from ai_marketplace_monitor.configure.item import ItemToolkit, item_guides
from ai_marketplace_monitor.configure.marketplace import MarketplaceToolkit

from aimm_facebook import FacebookItemConfig
from tests.configure_util import ONE_ITEM, make_ws

T = ItemToolkit()


KITS: Dict[str, Any] = {"marketplace": MarketplaceToolkit(), "item": T}


async def ws_for(tmp_path: Path, text: str, answers: Any = None) -> Any:
    return await make_ws(tmp_path, text, answers, toolkits=KITS)


# --- field guides -------------------------------------------------------------------------
def test_every_field_has_one_guide() -> None:
    expected = {f.name for f in fields(FacebookItemConfig)} - {
        "name",
        "request",
        "monitor_config",
        "searched_count",
    }
    names = [g.name for g in item_guides()]
    assert sorted(names) == sorted(expected) and len(names) == len(set(names))


async def test_an_item_city_must_come_from_a_pasted_url(tmp_path: Path) -> None:
    ws = await ws_for(tmp_path, ONE_ITEM)
    draft = T.view(ws, "gopro")
    draft.values = {"search_phrases": ["gopro"], "search_city": "houston"}  # the marketplace's
    assert T.validate(ws, draft) == []
    draft.values["search_city"] = "dallas"
    assert "Never guess" in T.validate(ws, draft)[0]
