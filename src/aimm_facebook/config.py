"""The options of Facebook marketplace and item sections.

A Facebook section has the options every marketplace shares (MarketItemCommonConfig),
Facebook's search filters (``condition``, ``date_listed``, ``delivery_method``,
``availability``, ``category``, ``sort_by``; see ``options.py``), and, in the marketplace
section, the Facebook account (``username`` and ``password``, or ``FACEBOOK_USERNAME`` and
``FACEBOOK_PASSWORD``) and the language of its pages (``language``, one of the
``[translation.*]`` sections). Its location (``search_city``) is a Facebook location code.
"""

import os
from dataclasses import dataclass
from typing import ClassVar, Dict, List

from aimm_core.marketplaces.base import (
    Fallback,
    ItemConfig,
    MarketplaceConfig,
    option,
)
from aimm_core.utils import BaseConfig, hilight

from .interval import MinSearchInterval
from .options import Availability, Category, Condition, DateListed, DeliveryMethod, SortBy
from .translation import Translator, select_translation, translator_of

DATE_LISTED_LABELS = {
    "all": DateListed.ANYTIME.value,
    "last 24 hours": DateListed.PAST_24_HOURS.value,
    "last 7 days": DateListed.PAST_WEEK.value,
    "last 30 days": DateListed.PAST_MONTH.value,
}


class FacebookLocation:
    """Facebook's search_city: its location codes (from a Marketplace URL or find_location)."""

    location_type: ClassVar[str] = "facebook"
    name: str

    def check_search_city(self: "FacebookLocation", city: str) -> None:
        # lowercase letters and numbers only
        if not city.replace("_", "").replace("-", "").isalnum() or any(c.isupper() for c in city):
            raise ValueError(
                f"Item {hilight(self.name)} search_city '{city}' has incorrect format.\n"
                f"Expected: lowercase letters and numbers only (e.g., 'sanfrancisco', 'newyork', 'toronto').\n"
                f"To get the correct value:\n"
                f"  1. Visit Facebook Marketplace\n"
                f"  2. Perform a search in your desired location\n"
                f"  3. Look at the URL: https://www.facebook.com/marketplace/XXXXX/search?query=...\n"
                f"  4. Use the XXXXX value (the text after 'marketplace/') as your search_city\n"
                f"Example: If URL is https://www.facebook.com/marketplace/sanfrancisco/search?query=item\n"
                f"         Then search_city = 'sanfrancisco'"
            )


def _values(enum: type) -> List[str]:
    return [x.value for x in enum]  # type: ignore[attr-defined]


@dataclass
class FacebookMarketItemCommonConfig(BaseConfig):
    """Options of Facebook marketplace and item sections that other marketplaces lack.

    ``date_listed``, ``delivery_method`` and ``availability`` may have a first and a later
    value: an item's first search uses the first, later searches the other.
    """

    condition: List[str] | None = option(Fallback.TRUTHY)
    date_listed: List[int] | None = option(Fallback.TRUTHY)
    delivery_method: List[str] | None = option(Fallback.TRUTHY)
    availability: List[str] | None = option(Fallback.TRUTHY)
    category: str | None = option(Fallback.TRUTHY)
    sort_by: str | None = option(Fallback.TRUTHY)

    def handle_condition(self: "FacebookMarketItemCommonConfig") -> None:
        if self.condition is None:
            return
        if isinstance(self.condition, str):
            self.condition = [self.condition]
        if not isinstance(self.condition, list) or not all(
            isinstance(x, str) and x in _values(Condition) for x in self.condition
        ):
            raise ValueError(
                f"Item {hilight(self.name)} condition must be one or more of "
                f"{', '.join(_values(Condition))}."
            )

    def handle_date_listed(self: "FacebookMarketItemCommonConfig") -> None:
        if self.date_listed is None:
            return
        if not isinstance(self.date_listed, list):
            self.date_listed = [self.date_listed]
        error = (
            f"Item {hilight(self.name)} date_listed must be one of 1, 7, and 30, or All, "
            f"Last 24 hours, Last 7 days, Last 30 days: {self.date_listed} provided."
        )
        values: List[int] = []
        for value in self.date_listed:
            if isinstance(value, str):
                if value.isdigit():
                    value = int(value)
                elif value.lower() in DATE_LISTED_LABELS:
                    value = DATE_LISTED_LABELS[value.lower()]
                else:
                    raise ValueError(error)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or int(value) not in _values(DateListed)
            ):
                raise ValueError(error)
            values.append(int(value))
        if len(values) > 2:
            raise ValueError(f"Item {hilight(self.name)} date_listed must have one or two values.")
        self.date_listed = values

    def handle_delivery_method(self: "FacebookMarketItemCommonConfig") -> None:
        if self.delivery_method is None:
            return
        if isinstance(self.delivery_method, str):
            self.delivery_method = [self.delivery_method]
        if (
            not isinstance(self.delivery_method, list)
            or len(self.delivery_method) > 2
            or not all(x in _values(DeliveryMethod) for x in self.delivery_method)
        ):
            raise ValueError(
                f"Item {hilight(self.name)} delivery_method must be one or two values of "
                f"{', '.join(_values(DeliveryMethod))}."
            )

    def handle_availability(self: "FacebookMarketItemCommonConfig") -> None:
        if self.availability is None:
            return
        if isinstance(self.availability, str):
            self.availability = [self.availability]
        if (
            not isinstance(self.availability, list)
            or len(self.availability) > 2
            or not all(x in _values(Availability) for x in self.availability)
        ):
            raise ValueError(
                f"Item {hilight(self.name)} availability must be one or two values of 'all', 'in', and 'out'."
            )

    def handle_category(self: "FacebookMarketItemCommonConfig") -> None:
        if self.category is None:
            return
        if not isinstance(self.category, str) or self.category not in _values(Category):
            raise ValueError(
                f"Item {hilight(self.name)} category must be one of {', '.join(_values(Category))}."
            )

    def handle_sort_by(self: "FacebookMarketItemCommonConfig") -> None:
        if self.sort_by is None:
            return
        if not isinstance(self.sort_by, str) or self.sort_by not in _values(SortBy):
            raise ValueError(
                f"Item {hilight(self.name)} sort_by must be one of {', '.join(_values(SortBy))}."
            )


@dataclass
class FacebookMarketplaceConfig(
    FacebookLocation, MinSearchInterval, MarketplaceConfig, FacebookMarketItemCommonConfig
):
    """The options of a [marketplace.*] section of Facebook. None of them is required."""

    username: str | None = None
    password: str | None = None
    # the enabled [translation.*] sections by language: filled in from the config
    # (FacebookMarketplace.section_defaults), not set by users
    translations: Dict[str, Dict[str, str]] | None = None
    # the language of Facebook's pages, one of the translations; English without it
    language: str | None = None

    def handle_username(self: "FacebookMarketplaceConfig") -> None:
        if self.username is None:
            self.username = os.environ.get("FACEBOOK_USERNAME")
        if self.username is not None and not isinstance(self.username, str):
            raise ValueError(f"Marketplace {self.name} username must be a string.")

    def handle_password(self: "FacebookMarketplaceConfig") -> None:
        if self.password is None:
            self.password = os.environ.get("FACEBOOK_PASSWORD")
        if self.password is not None and not isinstance(self.password, str):
            raise ValueError(f"Marketplace {self.name} password must be a string.")

    def handle_translations(self: "FacebookMarketplaceConfig") -> None:
        if self.translations is None:
            return
        if not isinstance(self.translations, dict) or not all(
            isinstance(v, dict) for v in self.translations.values()
        ):
            raise ValueError(
                f"Marketplace {self.name} translations must be [translation.*] sections."
            )

    def handle_language(self: "FacebookMarketplaceConfig") -> None:
        if self.language is None:
            return
        if not isinstance(self.language, str):
            raise ValueError(
                f"Marketplace {hilight(self.name)} language, if specified, must be a string."
            )
        if select_translation(self.language, self.translations or {}) is None:
            raise ValueError(f"Translation for language {self.language} is not supported.")

    def translator(self: "FacebookMarketplaceConfig") -> Translator:
        """The labels of Facebook's pages in the section's language."""
        found = (
            select_translation(self.language, self.translations or {}) if self.language else None
        )
        return translator_of(found[1]) if found else Translator()


@dataclass
class FacebookItemConfig(
    FacebookLocation, MinSearchInterval, ItemConfig, FacebookMarketItemCommonConfig
):
    pass
