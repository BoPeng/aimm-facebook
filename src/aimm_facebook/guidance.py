"""What Facebook Marketplace tells the configure chat and the web UI, as plain data.

The marketplace's guidance hooks (``FacebookMarketplace.option_help``, ``playbook``,
``starter_config``, ``form_schema``, ``item_form_schema``, ``configure_tools``) return what is
here. The configure tools are plain dicts, so that aimm-facebook needs no import of
aimm-configure, and none of them opens Facebook.
"""

from pathlib import Path
from typing import Any, Dict, List, Mapping

from .options import Availability, Category, Condition, DateListed, DeliveryMethod, SortBy
from .pages import RADIUS_CHOICES
from .search_url import options_from_url

# the built-in [region.*] sections (Facebook location codes) and [translation.*] sections
# (Facebook's page labels in other languages)
SYSTEM_CONFIG = Path(__file__).parent / "system_config.toml"
# what Facebook adds to the chat's playbooks: playbooks/<name>.md
PLAYBOOKS = Path(__file__).parent / "playbooks"

STARTER_CONFIG = """\
[marketplace.facebook]
# aimm logs in with the environment variables FACEBOOK_USERNAME and
# FACEBOOK_PASSWORD, and saves the session so that a restart does not
# log in again
search_city = "houston"
"""

# the Facebook page labels aimm looks for (the translator(...) calls in this package): what a
# [translation.*] section translates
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
    "Sold",
    "Pending",
    # in seller.py, which reads what a seller's panel and profile say
    "Highly rated",
    "out of 5",
    "active listing",
    "Based on",
    "ratings",
    "strengths",
    "Seller reviews",
    "Like",
    "No listings found",
]

# the [region.*] sections aimm-facebook defines (system_config.toml)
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


def _values(enum: type) -> str:
    return ", ".join(f"`{x.value}`" for x in enum)  # type: ignore[attr-defined]


TWO_VALUES = (
    " One or two values: the first search of an item uses the first, later ones the other."
)

OPTION_HELP: Dict[str, str] = {
    "search_city": (
        "Facebook: its code for the place (from find_location, or after /marketplace/ in a "
        'Marketplace URL the user pastes), e.g. `["houston"]` or `["111979382146893"]`'
    ),
    "radius": (
        "Facebook: in the unit it shows (miles in the US, km elsewhere); it offers "
        + ", ".join(str(r) for r in RADIUS_CHOICES[:-1])
        + f" and {RADIUS_CHOICES[-1]}; Facebook's default without it"
    ),
    "username": (
        "required, since aimm searches only while logged in to Facebook; only ever "
        '`"${FACEBOOK_USERNAME}"` (read from FACEBOOK_USERNAME without it). A secret.'
    ),
    "password": (
        "required, since aimm searches only while logged in to Facebook; only ever "
        '`"${FACEBOOK_PASSWORD}"` (read from FACEBOOK_PASSWORD without it). A secret.'
    ),
    "language": (
        "only if the user's Facebook is not in English: the name of a [translation.*] "
        "section with Facebook's labels in that language (built in: es, zh, sv)"
    ),
    "translations": "never set: aimm fills it in from the [translation.*] sections",
    "condition": f"the item's condition: a list of {_values(Condition)}; all without it",
    "date_listed": (
        "how recently listed, in days: "
        + ", ".join(str(x.value) for x in DateListed if x.value)
        + " (0 for any time)."
        + TWO_VALUES
    ),
    "delivery_method": f"a list of {_values(DeliveryMethod)}." + TWO_VALUES,
    "availability": (
        f"whether to include listings that are out of stock: {_values(Availability)}." + TWO_VALUES
    ),
    "category": (
        f"only if everything searched here is in one Facebook category: one of {_values(Category)}"
    ),
    "sort_by": f"the order of the results: one of {_values(SortBy)}; Facebook's suggested order without it",
}


def playbook(name: str) -> str:
    """Facebook's addendum to the configure chat's playbook ``name`` ('' if it has none)."""
    path = PLAYBOOKS / f"{name}.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    if name == "translation":
        text += "\nThe labels aimm looks for: " + ", ".join(f'"{x}"' for x in LABELS) + ".\n"
    return text


def _options_from_url(section: Mapping[str, Any], url: str) -> Dict[str, Any]:
    """The configure tool: the options of a pasted Marketplace URL (``search_url.py``)."""
    return options_from_url(url)


def configure_tools(provider: str) -> List[Dict[str, Any]]:
    """The tools Facebook adds to the configure chat, as ``<provider>.<name>``."""
    return [
        {
            "name": "options_from_url",
            "help": (
                "Reads a Facebook Marketplace search URL the user pasted, without opening "
                "Facebook: its location code (search_city), search phrase, price range, "
                "condition, category, date listed, delivery method, availability and sort "
                "order, as aimm options for an item or the marketplace section, with notes "
                "on what the URL cannot say (the radius)."
            ),
            "args": {"url": "the URL the user pasted (or the text that has it)"},
            "run": _options_from_url,
        }
    ]


def _field(key: str, label: str, kind: str = "text", **extra: Any) -> Dict[str, Any]:
    """A form field as the web UI renders it; ``kind`` is its type."""
    return {"key": key, "label": label, "type": kind, **extra}


def _options(enum: type, labels: Dict[str, str] | None = None) -> List[Dict[str, str]]:
    return [
        {"value": str(x.value), "label": (labels or {}).get(str(x.value), str(x.value))}
        for x in enum  # type: ignore[attr-defined]
    ]


CATEGORIES = [{"value": "", "label": "(any)"}] + [
    {"value": x.value, "label": x.name.replace("_", " ").capitalize()} for x in Category
]
AVAILABILITY = _options(Availability, {"all": "All", "in": "In stock", "out": "Out of stock"})
CONDITIONS = _options(
    Condition,
    {
        "new": "New",
        "used_like_new": "Used, like new",
        "used_good": "Used, good",
        "used_fair": "Used, fair",
    },
)
DATES = [
    {"value": "1", "label": "Last 24 hours"},
    {"value": "7", "label": "Last 7 days"},
    {"value": "30", "label": "Last 30 days"},
]
DELIVERY = [
    {"value": "local_pick_up", "label": "Local pick-up"},
    {"value": "shipping", "label": "Shipping"},
]
SORTS = _options(
    SortBy,
    {
        "suggested": "Suggested",
        "new": "Newest first",
        "price_ascend": "Price: lowest first",
        "price_descend": "Price: highest first",
        "distance_ascend": "Distance: nearest first",
    },
)

# Facebook's search filters, in a marketplace or an item section
FILTERS = [
    _field("category", "Category", "select", group="Filters", options=CATEGORIES),
    _field("condition", "Condition", "checkboxes", options=CONDITIONS),
    _field("availability", "Availability", "checkboxes", options=AVAILABILITY),
    _field("date_listed", "Date listed", "checkboxes", options=DATES),
    _field("delivery_method", "Delivery method", "checkboxes", options=DELIVERY),
    _field("sort_by", "Sort by", "select", options=SORTS),
]

FORM_SCHEMA: List[Dict[str, Any]] = [
    _field(
        "username",
        "Facebook username (email)",
        help='Your Facebook login, e.g. "${FACEBOOK_USERNAME}".',
        secret=True,
    ),
    _field(
        "password",
        "Facebook password",
        "password",
        help='e.g. "${FACEBOOK_PASSWORD}". Leave blank to keep the current password.',
        secret=True,
    ),
    _field(
        "language",
        "Language",
        advanced=True,
        help="The language of your Facebook, if not English: a [translation.*] section.",
    ),
    _field(
        "search_city",
        "Search city",
        required=True,
        help="The location code in a Facebook Marketplace URL, e.g. 'houston'.",
    ),
    _field(
        "search_region",
        "Search region",
        "select",
        options=[{"value": "", "label": "(none)"}]
        + [{"value": r, "label": r} for r in BUILT_IN_REGIONS],
        help="A region of several cities.",
    ),
    _field(
        "radius",
        "Search radius",
        "number",
        advanced=True,
        help="In the unit Facebook shows (miles in the US); one per search city.",
    ),
    *[{**f, "advanced": True} for f in FILTERS],
]

ITEM_FORM_SCHEMA: List[Dict[str, Any]] = [{**f, "advanced": True} for f in FILTERS]
