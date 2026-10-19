"""What Facebook Marketplace adds to the web UI: the Marketplace hooks it overrides."""

import os
from typing import Any, Dict, List, Tuple, Type

# the [region.*] sections aimm defines for Facebook (system_config.toml)
BUILT_IN_REGIONS = [
    "usa",
    "usa_full",
    "can",
    "mex",
    "bra",
    "arg",
    "aus",
    "aus_miles",
    "nzl",
    "ind",
    "gbr",
    "fra",
    "spa",
]

# a field that can also be set per item in [item.*] to override the marketplace default
OV = "Can be overridden per-item in [item.*] sections."

CATEGORIES = [
    {"value": "", "label": "(any)"},
    {"value": "vehicles", "label": "Vehicles"},
    {"value": "propertyrentals", "label": "Property rentals"},
    {"value": "apparel", "label": "Apparel"},
    {"value": "electronics", "label": "Electronics"},
    {"value": "entertainment", "label": "Entertainment"},
    {"value": "family", "label": "Family"},
    {"value": "freestuff", "label": "Free stuff"},
    {"value": "free", "label": "Free"},
    {"value": "garden", "label": "Garden"},
    {"value": "hobbies", "label": "Hobbies"},
    {"value": "homegoods", "label": "Home goods"},
    {"value": "homeimprovement", "label": "Home improvement"},
    {"value": "homesales", "label": "Home sales"},
    {"value": "musicalinstruments", "label": "Musical instruments"},
    {"value": "officesupplies", "label": "Office supplies"},
    {"value": "petsupplies", "label": "Pet supplies"},
    {"value": "sportinggoods", "label": "Sporting goods"},
    {"value": "tickets", "label": "Tickets"},
    {"value": "toys", "label": "Toys"},
    {"value": "videogames", "label": "Video games"},
]

AVAILABILITY = [
    {"value": "all", "label": "All"},
    {"value": "in", "label": "In stock"},
    {"value": "out", "label": "Out of stock"},
]

CONDITIONS = [
    {"value": "new", "label": "New"},
    {"value": "used_like_new", "label": "Used — like new"},
    {"value": "used_good", "label": "Used — good"},
    {"value": "used_fair", "label": "Used — fair"},
]


def _field(key: str, label: str, kind: str = "text", **extra: Any) -> Dict[str, Any]:
    """A form field as the web UI renders it; ``kind`` is its type."""
    return {"key": key, "label": label, "type": kind, **extra}


class FacebookWebUIHooks:
    """Mixed into FacebookMarketplace."""

    @classmethod
    def login_env_names(cls: Type["FacebookWebUIHooks"]) -> Tuple[str, ...]:
        return ("FACEBOOK_USERNAME", "FACEBOOK_PASSWORD")

    @classmethod
    def login_credentials_from_env(cls: Type["FacebookWebUIHooks"]) -> "Tuple[str, str] | None":
        username = os.environ.get("FACEBOOK_USERNAME")
        password = os.environ.get("FACEBOOK_PASSWORD")
        return (username, password) if username and password else None

    @classmethod
    def form_schema(cls: Type["FacebookWebUIHooks"]) -> List[Dict[str, Any]]:
        return [
            # ---- Left column: Facebook-specific ----
            _field(
                "username",
                "Facebook username (email)",
                column="left",
                help="Your Facebook login email.",
            ),
            _field(
                "password",
                "Facebook password",
                "password",
                column="left",
                help="Leave blank to keep the current password.",
            ),
            _field(
                "login_wait_time",
                "Login wait time (seconds)",
                "number",
                column="left",
                help="Seconds to wait after Facebook login for 2FA / captcha. Default: 60.",
            ),
            _field(
                "language",
                "Language",
                column="left",
                advanced=True,
                help="Non-English Facebook locale — must match a [translation.*] section.",
            ),
            # ---- Right column: Shared — can be overridden per-item ----
            _field(
                "search_city",
                "Search city",
                required=True,
                column="right",
                help="City code from the Facebook Marketplace URL (lowercase, e.g. 'houston').",
            ),
            _field(
                "search_region",
                "Search region",
                "select",
                column="right",
                options=[{"value": "", "label": "(none)"}]
                + [{"value": r, "label": r} for r in BUILT_IN_REGIONS],
                help="Pre-defined region (expands to multiple cities).",
            ),
            # ---- Filters (advanced, overridable) ----
            _field(
                "category",
                "Category",
                "select",
                group="Filters",
                advanced=True,
                column="right",
                options=CATEGORIES,
                help="Marketplace listing category.",
            ),
            _field(
                "condition",
                "Condition",
                "checkboxes",
                advanced=True,
                column="right",
                options=CONDITIONS,
                help="Filter by item condition. " + OV,
            ),
            _field(
                "availability",
                "Availability",
                "checkboxes",
                advanced=True,
                column="right",
                options=AVAILABILITY,
            ),
            _field(
                "date_listed",
                "Date listed",
                "checkboxes",
                advanced=True,
                column="right",
                options=[
                    {"value": "1", "label": "Last 24 hours"},
                    {"value": "7", "label": "Last 7 days"},
                    {"value": "30", "label": "Last 30 days"},
                ],
            ),
            _field(
                "delivery_method",
                "Delivery method",
                "checkboxes",
                advanced=True,
                column="right",
                options=[
                    {"value": "local_pick_up", "label": "Local pick-up"},
                    {"value": "shipping", "label": "Shipping"},
                ],
            ),
            _field(
                "seller_locations",
                "Seller locations",
                advanced=True,
                column="right",
                help="Comma-separated location names to filter by.",
            ),
            _field(
                "exclude_sellers",
                "Exclude sellers",
                advanced=True,
                column="right",
                help="Comma-separated seller names to skip.",
            ),
            # ---- Pricing ----
            _field(
                "min_price",
                "Min price",
                group="Pricing",
                advanced=True,
                column="right",
                help="e.g. '50' or '50 USD'",
            ),
            _field(
                "max_price",
                "Max price",
                advanced=True,
                column="right",
                help="e.g. '300' or '300 USD'",
            ),
            # ---- Location ----
            _field(
                "radius",
                "Search radius (km)",
                group="Location",
                advanced=True,
                column="right",
                help="Comma-separated radius per city (must match search_city count).",
            ),
            _field(
                "currency",
                "Currency",
                advanced=True,
                column="right",
                help="Comma-separated currency code per city, e.g. 'USD, CAD'.",
            ),
            # ---- AI evaluation ----
            _field(
                "ai",
                "AI backends",
                group="AI evaluation",
                advanced=True,
                column="right",
                help="Comma-separated [ai.*] names.",
            ),
            _field(
                "rating",
                "AI rating threshold",
                advanced=True,
                column="right",
                help="1–5 (or two values: initial, subsequent).",  # noqa: RUF001
            ),
            _field(
                "prompt",
                "AI prompt",
                "textarea",
                advanced=True,
                column="right",
                help="Custom evaluation prompt (replaces default).",
            ),
            _field(
                "extra_prompt",
                "Extra prompt",
                "textarea",
                advanced=True,
                column="right",
                help="Additional text appended before the rating prompt.",
            ),
            _field(
                "rating_prompt",
                "Rating prompt",
                "textarea",
                advanced=True,
                column="right",
                help="Custom rating instructions (replaces default 1–5 scale).",  # noqa: RUF001
            ),
            # ---- Notification ----
            _field(
                "notify",
                "Notify users",
                group="Notification",
                advanced=True,
                column="right",
                help="Comma-separated [user.*] names. Default: all users.",
            ),
            # ---- Schedule ----
            _field(
                "search_interval",
                "Search interval",
                group="Schedule",
                advanced=True,
                column="right",
                help="Duration, e.g. '30m', '1h'. Default: 30 min.",
            ),
            _field(
                "max_search_interval",
                "Max search interval",
                advanced=True,
                column="right",
                help="Upper bound for random interval jitter. Default: 150% of search interval.",
            ),
            _field(
                "start_at",
                "Start at",
                advanced=True,
                column="right",
                help="Comma-separated time patterns: 'HH:MM', '*:MM', '*:*:SS'.",
            ),
        ]

    @classmethod
    def item_form_schema(cls: Type["FacebookWebUIHooks"]) -> List[Dict[str, Any]]:
        return [
            _field(
                "category", "Category", "select", column="right", advanced=True, options=CATEGORIES
            ),
            _field(
                "availability",
                "Availability",
                "checkboxes",
                column="right",
                advanced=True,
                options=AVAILABILITY,
            ),
        ]
