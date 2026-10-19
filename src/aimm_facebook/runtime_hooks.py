"""What Facebook Marketplace adds to the monitor, the config and the AI: the Marketplace hooks it overrides."""

from pathlib import Path
from typing import Type

from ai_marketplace_monitor.listing import Listing
from ai_marketplace_monitor.seller import Seller

# the built-in [region.*] sections (Facebook location codes) and [translation.*] sections
# (Facebook's page labels in other languages)
SYSTEM_CONFIG = Path(__file__).parent / "system_config.toml"

STARTER_CONFIG = """\
[marketplace.facebook]
# Logs in with the environment variables FACEBOOK_USERNAME and
# FACEBOOK_PASSWORD (in Docker, pass them to the container). They also
# protect the web UI when it is exposed on a network (--webui-host), as
# in Docker. On localhost (127.0.0.1) the web UI needs no password.
search_city = "houston"
"""


class FacebookRuntimeHooks:
    """Mixed into FacebookMarketplace."""

    @classmethod
    def listing_needs_browser(cls: Type["FacebookRuntimeHooks"], post_url: str) -> bool:
        """Whether checking a listing must open Facebook.

        It must for a listing not read before (or read before aimm read sellers), and for one
        whose seller's profile is due.
        """
        cached = Listing.from_cache(post_url)
        if cached is None or not cached.seller_parsed:
            return True
        if not cached.seller_id:
            return False
        seller = Seller.from_cache(cached.seller_id)
        return seller is None or seller.needs_profile()

    @classmethod
    def system_config_path(cls: Type["FacebookRuntimeHooks"]) -> Path:
        return SYSTEM_CONFIG

    @classmethod
    def starter_config(cls: Type["FacebookRuntimeHooks"]) -> str:
        return STARTER_CONFIG
