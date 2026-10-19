"""What Facebook Marketplace adds to the configure chat (aimm configure): the Marketplace hooks it overrides."""

import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Type

from .config import Availability, Category
from .location import FacebookLocations
from .pages import RADIUS_CHOICES
from .seller import seller_id_from_url

# what Facebook adds to the chat's playbooks: playbooks/<name>.md
PLAYBOOKS = Path(__file__).parent / "playbooks"

# the location code in a Marketplace URL: facebook.com/marketplace/<code>/search?...
_URL_CODE = re.compile(r"facebook\.com/marketplace/([A-Za-z0-9_-]+)", re.IGNORECASE)
_NOT_A_LOCATION = {
    "search",
    "category",
    "item",
    "you",
    "create",
    "inbox",
    "saved",
    "notifications",
}

# the Facebook page labels aimm looks for (the translator(...) calls in this package)
LABELS: List[str] = [
    "Collection of Marketplace items",
    "Browse Marketplace",
    "Condition",
    "Description",
    "Details",
    "Location is approximate",
    "About this vehicle",
    "Seller's description",
    "See more",
    "See less",
    "Joined Facebook in",
    "Inventory availability status",
    "Location:",
    "Change location",
    "Radius",
    "Apply",
    "Sold & out of stock",
    # in seller.py, which reads what a seller's panel and profile say
    "Highly rated",
    "out of 5",
    "active listing",
    "Based on",
    "ratings",
    "strengths",
    "Seller reviews",
    "Like",
    "Sold",
    "No listings found",
]


class FacebookConfigureHooks:
    """Mixed into FacebookMarketplace."""

    # a location code cannot be worked out from a place's name
    strict_locations = True

    @classmethod
    def find_location(
        cls: Type["FacebookConfigureHooks"], place: str
    ) -> List[Dict[str, Any]] | None:
        """Facebook Marketplace's places for what the user typed, with their location codes."""
        return [
            {"place": p.label, "detail": p.detail, "search_city": p.code}
            for p in FacebookLocations().find(place)
        ]

    @classmethod
    def location_from_url(cls: Type["FacebookConfigureHooks"], text: str) -> str | None:
        """The location code of a Marketplace URL: the segment after /marketplace/."""
        for match in _URL_CODE.finditer(text):
            if match.group(1) not in _NOT_A_LOCATION:
                return match.group(1)
        return None

    @classmethod
    def seller_id_from_url(cls: Type["FacebookConfigureHooks"], text: str) -> str:
        """The seller id of a /marketplace/profile/<id> URL, or of an id."""
        text = text.strip()
        return text if text.isdigit() else seller_id_from_url(text)

    @classmethod
    def option_help(cls: Type["FacebookConfigureHooks"]) -> Mapping[str, Any]:
        from ai_marketplace_monitor.configure.marketplace import TWO_VALUES, enum_values
        from ai_marketplace_monitor.configure.toolkits import FieldGuide

        radius = ", ".join(str(r) for r in RADIUS_CHOICES[:-1]) + f" and {RADIUS_CHOICES[-1]}"
        return {
            "search_city": FieldGuide(
                "search_city",
                "Facebook: its code for the place (find_city's `facebook`, or after "
                "/marketplace/ in a Marketplace URL the user pastes)",
                'Facebook: e.g. `["houston"]` or `["111979382146893"]`',
            ),
            "radius": FieldGuide(
                "radius",
                f"Facebook: in the unit it shows elsewhere; it offers {radius}",
                "",
                "Facebook's default",
            ),
            "login_wait_time": FieldGuide(
                "login_wait_time",
                "deprecated and ignored (aimm waits until the login finishes); never set it, "
                "and remove it when the section has it",
                "do not set",
                "aimm waits until the login finishes",
            ),
            "username": FieldGuide(
                "username",
                "required, since aimm searches only while logged in to Facebook; set it unless "
                "the user keeps it in the FACEBOOK_USERNAME environment variable",
                '`"${FACEBOOK_USERNAME}"`',
                "read from FACEBOOK_USERNAME; required",
                secret=True,
            ),
            "password": FieldGuide(
                "password",
                "required, since aimm searches only while logged in to Facebook; set it unless "
                "the user keeps it in the FACEBOOK_PASSWORD environment variable",
                '`"${FACEBOOK_PASSWORD}"`',
                "read from FACEBOOK_PASSWORD; required",
                secret=True,
            ),
            "availability": FieldGuide(
                "availability",
                "whether to include listings that are out of stock",
                f"list of {enum_values(Availability)}.{TWO_VALUES}",
                "all",
            ),
            "category": FieldGuide(
                "category",
                "only if everything searched here is in one Facebook category",
                f"one of {enum_values(Category)}",
                "all categories",
            ),
        }

    @classmethod
    def playbook(cls: Type["FacebookConfigureHooks"], name: str) -> str:
        path = PLAYBOOKS / f"{name}.md"
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    @classmethod
    def translation_labels(cls: Type["FacebookConfigureHooks"]) -> List[str]:
        return list(LABELS)
