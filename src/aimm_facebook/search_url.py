"""The options in a Facebook Marketplace URL that a user pasted, read without Facebook.

A search URL says where (the location code after ``/marketplace/``), what (``query``), and
Facebook's filters as URL parameters, which are what ``FacebookMarketplace.search_pages``
writes: ``minPrice``, ``maxPrice``, ``itemCondition``, ``daysSinceListed``,
``deliveryMethod``, ``availability``, ``category`` (or a category in the path, as in
``/marketplace/houston/vehicles``) and ``sortBy``.
"""

import re
from typing import Any, Dict, List
from urllib.parse import parse_qs, urlsplit

from .options import SORT_BY_PARAM, Availability, Category, Condition, DateListed, DeliveryMethod

# the location code in a Marketplace URL: facebook.com/marketplace/<code>/search?...
LOCATION_CODE = re.compile(r"facebook\.com/marketplace/([A-Za-z0-9_-]+)", re.IGNORECASE)
# path segments after /marketplace/ that are not a location (nor are Facebook's categories)
NOT_A_LOCATION = {
    "search",
    "category",
    "item",
    "profile",
    "you",
    "create",
    "inbox",
    "saved",
    "notifications",
}
_URL = re.compile(r"(?:https?://)?(?:[a-z0-9-]+\.)*facebook\.com/\S*", re.IGNORECASE)
_CATEGORIES = {c.value for c in Category}
_SORT_BY = {v: k for k, v in SORT_BY_PARAM.items()}


def location_code(text: str) -> str | None:
    """The location code of the first Marketplace URL in ``text`` that has one."""
    for match in LOCATION_CODE.finditer(text):
        code = match.group(1)
        if code.lower() not in NOT_A_LOCATION and code.lower() not in _CATEGORIES:
            return code
    return None


def _price(value: str) -> int | float | None:
    try:
        number = float(value.replace(",", ""))
    except ValueError:
        return None
    return int(number) if number == int(number) else number


def options_from_url(text: str) -> Dict[str, Any]:
    """The aimm options a pasted Marketplace URL sets, and the parts of it aimm cannot use.

    Returns ``options`` (``search_city``, ``search_phrases``, ``min_price``, ``category``,
    ...), ``ignored`` (URL parameters that are no aimm option) and ``notes``. Raises
    ValueError if ``text`` has no Facebook Marketplace URL.
    """
    match = _URL.search(text.strip())
    if not match:
        raise ValueError("There is no Facebook Marketplace URL in the text.")
    url = match.group(0).rstrip(".,;)>\"'")
    parts = urlsplit(url if "://" in url else f"https://{url}")
    segments = [s for s in parts.path.split("/") if s]
    if not segments or segments[0].lower() != "marketplace":
        raise ValueError(f"{url} is not a Facebook Marketplace URL.")
    segments = segments[1:]
    if segments[:1] in (["item"], ["profile"]):
        raise ValueError(
            f"{url} is a listing or a seller, not a search: ask for the URL of a search "
            "results page."
        )
    options: Dict[str, Any] = {}
    ignored: Dict[str, str] = {}
    notes: List[str] = []

    code = location_code(f"facebook.com{parts.path}")
    if code:
        options["search_city"] = [code]
    else:
        notes.append(
            "The URL has no location code: it is Facebook's default location. Ask for the URL "
            "after the location is set, or use find_location."
        )
    category = next((s.lower() for s in segments if s.lower() in _CATEGORIES), None)

    for key, values in parse_qs(parts.query, keep_blank_values=False).items():
        value = values[-1].strip()
        if key == "query":
            options["search_phrases"] = [value]
        elif key in ("minPrice", "maxPrice") and _price(value) is not None:
            options["min_price" if key == "minPrice" else "max_price"] = _price(value)
        elif key == "itemCondition":
            conditions = [c for c in re.split(r"[,\s]+", value) if c]
            if conditions and all(c in {x.value for x in Condition} for c in conditions):
                options["condition"] = conditions
            else:
                ignored[key] = value
        elif key == "daysSinceListed" and value.isdigit():
            if int(value) in {x.value for x in DateListed}:
                options["date_listed"] = [int(value)]
            else:
                ignored[key] = value
        elif key == "deliveryMethod" and value in {x.value for x in DeliveryMethod}:
            options["delivery_method"] = [value]
        elif key == "availability" and value in {x.value for x in Availability}:
            options["availability"] = [value]
        elif key == "category" and value.lower() in _CATEGORIES:
            category = value.lower()
        elif key == "sortBy" and value in _SORT_BY:
            options["sort_by"] = _SORT_BY[value]
        else:
            ignored[key] = value
    if category:
        options["category"] = category
    if "min_price" in options or "max_price" in options:
        notes.append("Prices are in the currency of the searched location.")
    if "radius" in ignored:
        notes.append(
            "Facebook ignores the radius in a URL (aimm sets it in the location dialog): ask "
            "the user for the distance they chose, in the unit Facebook shows, for radius."
        )
    if "search_phrases" in options:
        notes.append(
            "search_phrases has the one phrase of the URL: suggest other phrases for the same "
            "thing."
        )
    return {"url": url, "options": options, "ignored": ignored, "notes": notes}
