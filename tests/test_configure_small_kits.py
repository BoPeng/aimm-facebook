"""The [region.*] and [translation.*] toolkits with Facebook's built-in regions and labels."""

import re
import sys
from pathlib import Path
from typing import Any, Dict

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


import ai_marketplace_monitor
from ai_marketplace_monitor.configure.flow import _opening
from ai_marketplace_monitor.configure.small_kits import (
    MonitorToolkit,
    RegionToolkit,
    TranslationToolkit,
    labels,
)
from ai_marketplace_monitor.configure.tools import ToolExecutor

import aimm_facebook
from aimm_facebook import FacebookMarketplace
from tests.configure_util import BASE, make_ws, ui_of, url

M, R, T = MonitorToolkit(), RegionToolkit(), TranslationToolkit()


KITS: Dict[str, Any] = {"monitor": M, "region": R, "translation": T}


async def ws_for(tmp_path: Path, text: str, answers: Any = None) -> Any:
    return await make_ws(tmp_path, text, answers, toolkits=KITS)


async def session(tmp_path: Path, text: str, answers: Any, only: Any) -> ToolExecutor:
    ex = ToolExecutor(await ws_for(tmp_path, text, answers), only=only)
    ex.guides_read.update(KITS)
    return ex


# --- [region.*] -------------------------------------------------------------------------------
async def test_a_new_region_needs_cities_from_pasted_urls(tmp_path: Path) -> None:
    ws = await ws_for(tmp_path, BASE)
    draft = R.view(ws, "gulf")
    assert R.missing(ws, draft) == [
        "search_city: the cities of the region, from find_city or pasted Marketplace URLs"
    ]
    draft.values = {"search_city": ["galveston", "portland"], "radius": 40}
    assert "Never guess" in R.validate(ws, draft)[0]
    ws.user_said.append(url("galveston"))  # portland is in a built-in region
    assert R.validate(ws, draft) == [] and R.missing(ws, draft) == []
    draft.values["city_name"] = ["Galveston"]
    assert "same length" in R.validate(ws, draft)[0]


async def test_a_built_in_region_can_be_changed_in_part(tmp_path: Path) -> None:
    ws = await ws_for(tmp_path, BASE)
    draft = R.view(ws, "usa")
    assert draft.is_new and R.missing(ws, draft) == []  # the built-in cities apply
    draft.values = {"radius": 300}
    assert R.validate(ws, draft) == []
    extra = R.show_extra(ws, draft)
    assert extra["built_in"]["search_city"] and "usa" in extra["built_in_regions"]
    assert "usa" in R.context(ws)["regions"]


# --- [translation.*] --------------------------------------------------------------------------
def test_labels_are_the_ones_aimm_looks_for() -> None:
    # the Facebook pages (marketplace, pages, seller) and aimm's generic seller module
    sources = [
        *sorted(Path(aimm_facebook.__file__).parent.glob("*.py")),
        Path(ai_marketplace_monitor.__file__).parent / "seller.py",
    ]
    used = {
        label
        for source in sources
        for label in re.findall(
            r"""translator\(\s*(?:"([^"]+)"|'([^']+)')""", source.read_text(encoding="utf-8")
        )
    }
    assert used, "no translator(...) calls found: the files moved?"
    used_labels = {a or b for a, b in used} - {"**unspecified**"}
    assert used_labels <= set(FacebookMarketplace.translation_labels())
    assert set(labels()) == set(FacebookMarketplace.translation_labels())


async def test_translation_checks(tmp_path: Path) -> None:
    ws = await ws_for(tmp_path, BASE)
    draft = T.view(ws, "de")
    assert T.missing(ws, draft) == ["locale: the language the user sees Facebook Marketplace in"]
    _, problems = T.change(draft, {"Price": "Preis"}, [], None)
    assert problems == ["`Price` is not a field of [translation.*]."]
    draft.values = {"locale": "German", "Condition": 3}
    assert T.validate(ws, draft) == ["`Condition` must be text."]
    draft.values = {"locale": "German", "Condition": "Zustand", "Seller's description": "x"}
    assert T.validate(ws, draft) == [] and T.missing(ws, draft) == []
    assert "must match the page exactly" in T.describe(draft)
    extra = T.show_extra(ws, draft)
    assert set(extra["built_in_examples"]) >= {"es", "zh"}
    assert extra["used_by_marketplaces"] == []


async def test_translation_is_saved_with_its_labels(tmp_path: Path) -> None:
    ex = await session(tmp_path, BASE, ["yes"], {("translation", "*")})
    values = (
        '{"locale": "German", "Condition": "Zustand", "Seller\'s description": "Beschreibung"}'
    )
    out = await ex.call(
        "section_update", {"section_type": "translation", "name": "de", "values": values}
    )
    assert out["ok"], out
    assert (await ex.call("save", {"message": ""}))["saved"]
    written = tomllib.loads((tmp_path / "config.toml").read_text(encoding="utf-8"))
    assert written["translation"]["de"] == {
        "locale": "German",
        "Condition": "Zustand",
        "Seller's description": "Beschreibung",
    }


async def test_start_lists_mine_and_built_in(tmp_path: Path) -> None:
    ws = await ws_for(tmp_path, BASE)
    assert await T.choose_target(ws.ui, ws, None) == "*"
    shown = ui_of(ws).said()[0]
    assert "no [translation.*] section yet" in shown and "Built in: es, zh, sv" in shown
    opening = _opening(ws, [("translation", "*"), ("translation", "*")])
    assert "You may change any [translation.*]. Ask the user" in opening
