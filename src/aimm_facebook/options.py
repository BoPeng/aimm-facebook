"""Facebook Marketplace's own search filters, and their values.

Facebook's search page takes the item's condition, how long ago it was listed, how it is
delivered, whether it is in stock, its category and the order of the results as URL
parameters (``itemCondition``, ``daysSinceListed``, ``deliveryMethod``, ``availability``,
``category``, ``sortBy``). The values are the ones the URL takes, but for ``sort_by``, whose
URL values are in ``SORT_BY_PARAM``.
"""

from enum import Enum


class Condition(Enum):
    NEW = "new"
    USED_LIKE_NEW = "used_like_new"
    USED_GOOD = "used_good"
    USED_FAIR = "used_fair"


class DateListed(Enum):
    ANYTIME = 0
    PAST_24_HOURS = 1
    PAST_WEEK = 7
    PAST_MONTH = 30


class DeliveryMethod(Enum):
    LOCAL_PICK_UP = "local_pick_up"
    SHIPPING = "shipping"
    ALL = "all"


class SortBy(Enum):
    SUGGESTED = "suggested"
    NEW = "new"
    PRICE_ASCEND = "price_ascend"
    PRICE_DESCEND = "price_descend"
    DISTANCE_ASCEND = "distance_ascend"


class Availability(Enum):
    ALL = "all"
    INSTOCK = "in"
    OUTSTOCK = "out"


class Category(Enum):
    VEHICLES = "vehicles"
    PROPERTY_RENTALS = "propertyrentals"
    APPAREL = "apparel"
    ELECTRONICS = "electronics"
    ENTERTAINMENT = "entertainment"
    FAMILY = "family"
    FREE_STUFF = "freestuff"
    FREE = "free"
    GARDEN = "garden"
    HOBBIES = "hobbies"
    HOME_GOODS = "homegoods"
    HOME_IMPROVEMENT = "homeimprovement"
    HOME_SALES = "homesales"
    MUSICAL_INSTRUMENTS = "musicalinstruments"
    OFFICE_SUPPLIES = "officesupplies"
    PET_SUPPLIES = "petsupplies"
    SPORTING_GOODS = "sportinggoods"
    TICKETS = "tickets"
    TOYS = "toys"
    VIDEO_GAMES = "videogames"


# Facebook's `sortBy` URL values by sort_by; `suggested` is Facebook's default, which the URL
# expresses by leaving the parameter out
SORT_BY_PARAM = {
    SortBy.NEW.value: "creation_time_descend",
    SortBy.PRICE_ASCEND.value: "price_ascend",
    SortBy.PRICE_DESCEND.value: "price_descend",
    SortBy.DISTANCE_ASCEND.value: "distance_ascend",
}
