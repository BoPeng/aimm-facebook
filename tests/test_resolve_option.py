"""Every option of a Facebook section declares how it falls back."""

from dataclasses import fields

from ai_marketplace_monitor.marketplaces.base import (
    MarketItemCommonConfig,
    option_fallbacks,
)
from ai_marketplace_monitor.utils import BaseConfig

from aimm_facebook import (
    FacebookItemConfig,
    FacebookMarketItemCommonConfig,
)


def test_every_common_option_except_search_region_declares_a_rule() -> None:
    base = {f.name for f in fields(BaseConfig)}
    common = {
        f.name
        for cls in (MarketItemCommonConfig, FacebookMarketItemCommonConfig)
        for f in fields(cls)
    } - base
    assert set(option_fallbacks(FacebookItemConfig)) == common - {"search_region"}
