"""Facebook Marketplace: login, search, listings and sellers in aimm's shared browser.

aimm's engine runs the search one step at a time (search pages, filters, listing details,
sellers, the AI) and keeps the data in its store. This class turns an item's options into
Facebook search URLs, and reads Facebook's pages (``pages.py``) in the shared Chromium of
aimm-browser, logged in with the user's Facebook account (``username`` and ``password``, or
``FACEBOOK_USERNAME`` and ``FACEBOOK_PASSWORD``).

The login is saved (``SESSION_FILE``), so that a restart does not log in again: Facebook asks
for a CAPTCHA or to approve each new login. When Facebook asks for one, aimm waits for the user
to complete it in the browser window, or on the web UI's browser view, for at most
``LOGIN_WAIT_LIMIT`` seconds.

Playwright's objects belong to the thread that made them, so every method that opens pages
runs on the browser's own thread (``browser.ThreadedSharedBrowser``).
"""

import json
import os
import re
import tempfile
import threading
import time
from itertools import repeat
from logging import Logger
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Sequence,
    Tuple,
    Type,
    TypeVar,
    cast,
)
from urllib.parse import quote, urlparse, urlsplit

from ai_marketplace_monitor.evaluations import EvaluationRecord
from ai_marketplace_monitor.listing import Listing
from ai_marketplace_monitor.marketplaces.base import MarketplaceConfig, SearchPage, resolve_option
from ai_marketplace_monitor.plugins import Resource
from ai_marketplace_monitor.seller import Seller
from ai_marketplace_monitor.utils import amm_home, hilight
from aimm_browser import BrowserMarketplace, browser_view, search_slot
from currency_converter import CurrencyConverter  # type: ignore

from . import guidance
from .browser import ThreadedSharedBrowser
from .config import FacebookItemConfig, FacebookMarketplaceConfig
from .location import FacebookLocations
from .options import SORT_BY_PARAM, Availability, Category, DateListed, DeliveryMethod, SortBy
from .pages import (
    FacebookLocationDialog,
    FacebookSearchResultPage,
    FacebookSellerProfilePage,
    listing_state,
    nearest_radius,
    parse_listing,
    radius_from_label,
)
from .seller import seller_id_from_url
from .translation import SECTION, Translator, check_translations, enabled_translations

if TYPE_CHECKING:
    from playwright.sync_api import Browser, BrowserContext, Page, StorageState

T = TypeVar("T")

# pages Facebook shows instead of the one asked for, until the user logs in
LOGIN_PATHS = ("/login", "/checkpoint", "/two_step_verification", "/recover")
LOGIN_CHECK_EVERY = 5  # seconds
LOGIN_REMINDER_EVERY = 5 * 60  # seconds
# how long aimm waits for the user to finish a login before the search fails (and is tried
# again later)
LOGIN_WAIT_LIMIT = 30 * 60  # seconds
# added to the reminders: users found that a login approved on the phone ends repeated CAPTCHAs
LOGIN_TWO_FACTOR_TIP = (
    "If Facebook keeps asking for a CAPTCHA, turn on two-factor authentication for your "
    "Facebook account (Accounts Center, Password and security): Facebook then asks you to "
    "confirm the login on your phone, which users found ends the repeated CAPTCHAs."
)
# the browser state of the last login, so that a restart does not log in again. It is a live
# session, readable only by the user, like the password in the config.
SESSION_FILE = amm_home / "facebook-session.json"
# seconds between listing pages when checking their status, as between search results
STATUS_CHECK_DELAY = 5

# the location code in a Marketplace URL: facebook.com/marketplace/<code>/search?...
_URL_CODE = re.compile(r"facebook\.com/marketplace/([A-Za-z0-9_-]+)", re.IGNORECASE)
_NOT_A_LOCATION = {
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


class NotLoggedInError(RuntimeError):
    """aimm is not logged in to Facebook, and could not (or may not) log in now."""


def _first_or_later(values: Sequence[Any] | None, item_config: FacebookItemConfig) -> Any:
    """The value of an option with a first and a later value (date_listed, ...)."""
    if not values:
        return None
    # the engine counts the search before it asks for its pages
    return values[0 if item_config.searched_count <= 1 else -1]


def _price(value: str, currency: str | None, logger: Logger | None) -> str:
    """A price option ("300" or "300 EUR") in the currency of the city searched."""
    if value.isdigit():
        return value
    price, unit = value.split(" ", 1)
    if currency and unit != currency:
        converted = str(int(CurrencyConverter().convert(int(price), unit, currency)))
        if logger:
            logger.debug(
                f"""{hilight("[Search]", "info")} Converting price {value} to {converted} {currency}"""
            )
        return converted
    return price


class FacebookMarketplace(BrowserMarketplace[FacebookMarketplaceConfig, FacebookItemConfig]):
    initial_url = "https://www.facebook.com/login/device-based/regular/login/"
    home_url = "https://www.facebook.com/"

    market_type = "facebook"
    config_class = FacebookMarketplaceConfig
    item_config_class = FacebookItemConfig
    supports_regions = True
    display_name = "Facebook Marketplace"
    type_description = "Facebook Marketplace (aimm logs in with your Facebook account)"
    # a section that names no market_type is a Facebook marketplace, when several are installed
    is_default = True
    # [translation.*]: Facebook's page labels in other languages
    owned_sections = (SECTION,)
    # a location code cannot be worked out from a place's name
    strict_locations = True

    # --- what Facebook adds to the config ---------------------------------------------------

    @classmethod
    def system_config_path(cls: Type["FacebookMarketplace"]) -> Path:
        return guidance.SYSTEM_CONFIG

    @classmethod
    def check_owned(cls: Type["FacebookMarketplace"], name: str, value: Any) -> None:
        if name == SECTION:
            check_translations(value)

    @classmethod
    def section_defaults(
        cls: Type["FacebookMarketplace"], name: str, owned: Mapping[str, Any]
    ) -> Dict[str, Any]:
        """Every section gets the enabled translations, for its ``language`` to choose from."""
        return {"translations": enabled_translations(owned.get(SECTION))}

    @classmethod
    def resources(cls: Type["FacebookMarketplace"]) -> Sequence[Type[Resource]]:
        """The shared Chromium, on a thread of its own."""
        return (ThreadedSharedBrowser,)

    @classmethod
    def validate_config(cls: Type["FacebookMarketplace"], config: MarketplaceConfig) -> None:
        """Aimm searches only while logged in: logged-out searches fail unpredictably."""
        if not getattr(config, "username", None) or not getattr(config, "password", None):
            raise ValueError(
                f"Marketplace {hilight(config.name)} needs a Facebook username and "
                "password: aimm searches only while logged in. Set the FACEBOOK_USERNAME and "
                "FACEBOOK_PASSWORD environment variables, or set them in "
                f"[marketplace.{config.name}] of the base config, e.g. "
                'username = "${FACEBOOK_USERNAME}" and password = "${FACEBOOK_PASSWORD}".'
            )

    # --- guidance for the configure chat and the web UI -------------------------------------

    @classmethod
    def starter_config(cls: Type["FacebookMarketplace"]) -> str:
        return guidance.STARTER_CONFIG

    @classmethod
    def option_help(cls: Type["FacebookMarketplace"]) -> Mapping[str, Any]:
        return dict(guidance.OPTION_HELP)

    @classmethod
    def playbook(cls: Type["FacebookMarketplace"], name: str) -> str:
        return guidance.playbook(name)

    @classmethod
    def form_schema(cls: Type["FacebookMarketplace"]) -> List[Dict[str, Any]]:
        return [dict(f) for f in guidance.FORM_SCHEMA]

    @classmethod
    def item_form_schema(cls: Type["FacebookMarketplace"]) -> List[Dict[str, Any]]:
        return [dict(f) for f in guidance.ITEM_FORM_SCHEMA]

    @classmethod
    def find_location(cls: Type["FacebookMarketplace"], place: str) -> List[Dict[str, Any]]:
        """Facebook Marketplace's places for what the user typed, with their location codes."""
        return [
            {"place": p.label, "detail": p.detail, "search_city": p.code}
            for p in FacebookLocations().find(place)
        ]

    @classmethod
    def location_from_url(cls: Type["FacebookMarketplace"], text: str) -> str | None:
        """The location code of a Marketplace URL: the segment after /marketplace/."""
        for match in _URL_CODE.finditer(text):
            if match.group(1).lower() not in _NOT_A_LOCATION:
                return match.group(1)
        return None

    @classmethod
    def seller_id_from_url(cls: Type["FacebookMarketplace"], text: str) -> str:
        """The seller id of a /marketplace/profile/<id> URL, or of an id."""
        text = text.strip()
        return text if text.isdigit() else seller_id_from_url(text)

    # --- URLs -------------------------------------------------------------------------------

    @classmethod
    def listing_url(cls: Type["FacebookMarketplace"], listing_id: str) -> str:
        return f"https://www.facebook.com/marketplace/item/{listing_id}/"

    @classmethod
    def listing_id(cls: Type["FacebookMarketplace"], listing: str) -> str:
        """The listing id of a Facebook Marketplace item URL or of an id, or '' if there is none."""
        listing = listing.strip()
        if listing.isdigit():
            return listing
        url = urlsplit(listing if "://" in listing else f"https://{listing}")
        host = (url.hostname or "").lower()
        if url.scheme not in ("http", "https") or not (
            host == "facebook.com" or host.endswith(".facebook.com")
        ):
            return ""
        match = re.fullmatch(r"/marketplace/item/(\d+)/?", url.path)
        return match.group(1) if match else ""

    @classmethod
    def seller_url(cls: Type["FacebookMarketplace"], seller_id: str) -> str:
        return f"https://www.facebook.com/marketplace/profile/{seller_id}/"

    # --- the instance -----------------------------------------------------------------------

    def __init__(
        self: "FacebookMarketplace",
        name: str,
        logger: Logger | None = None,
        browser: "Browser | BrowserContext | None" = None,
    ) -> None:
        # the engine makes marketplaces as cls(name, logger); a browser is given only to
        # use it instead of the shared one (tests, the configure chat)
        super().__init__(name, browser, logger)
        self.translator = Translator()
        # whether the browser was given, rather than the shared one of the run
        self.own_browser = browser is not None
        # set when the engine stops the marketplace, so that a wait for a login ends
        self.stopping = threading.Event()

    @classmethod
    def get_config(cls: Type["FacebookMarketplace"], **kwargs: Any) -> FacebookMarketplaceConfig:
        return FacebookMarketplaceConfig(**kwargs)

    @classmethod
    def get_item_config(cls: Type["FacebookMarketplace"], **kwargs: Any) -> FacebookItemConfig:
        return FacebookItemConfig(**kwargs)

    def configure(self: "FacebookMarketplace", config: FacebookMarketplaceConfig) -> None:
        super().configure(config)
        self.translator = config.translator()

    def set_browser(
        self: "FacebookMarketplace", browser: "Browser | BrowserContext | None" = None
    ) -> None:
        super().set_browser(browser)
        if browser is not None:
            self.own_browser = True

    def stop(self: "FacebookMarketplace") -> None:
        self.stopping.set()
        super().stop()

    def _shared_browser(self: "FacebookMarketplace") -> ThreadedSharedBrowser | None:
        if self.own_browser or self.resource_pool is None:
            return None
        return self.resource_pool.get(ThreadedSharedBrowser)

    def _in_browser(self: "FacebookMarketplace", fn: Callable[..., T], *args: Any) -> T:
        """Call ``fn`` on the thread of the shared browser (here if the browser was given)."""
        shared = self._shared_browser()
        return fn(*args) if shared is None else shared.run(fn, *args)

    def _stopping(self: "FacebookMarketplace") -> bool:
        shared = self._shared_browser()
        return self.stopping.is_set() or (shared is not None and shared.stopping.is_set())

    # --- the login --------------------------------------------------------------------------

    def _refuse_login(self: "FacebookMarketplace") -> NotLoggedInError:
        """A passive marketplace (the configure chat's) never logs in: it says so instead."""
        return NotLoggedInError(
            "aimm's browser is not logged in to Facebook: start aimm (aimm run) and finish "
            "logging in to Facebook first."
        )

    def login(self: "FacebookMarketplace") -> None:
        if self.passive:
            raise self._refuse_login()
        self.page = self.create_page(swap_proxy=True)
        if self.resume_session():
            return

        self.goto_url(self.initial_url)
        page = self.page
        if self.logger:
            self.logger.debug("[Login] Checking for cookie consent pop-up...")
        try:
            allow_button_locator = page.get_by_role(
                "button",
                name=re.compile(r"Allow all cookies|Allow cookies|Accept All", re.IGNORECASE),
            )
            if allow_button_locator.is_visible():
                allow_button_locator.click()
                page.wait_for_timeout(2000)
                if self.logger:
                    self.logger.debug(
                        f"""{hilight("[Login]", "succ")} Allow all cookies' button clicked."""
                    )
        except Exception as e:
            if self.logger:
                self.logger.warning(
                    f"{hilight('[Login]', 'fail')} Could not handle cookie pop-up (or it was not present): {e!s}"
                )

        try:
            if self.config.username:
                time.sleep(2)
                selector = page.wait_for_selector('input[name="email"]')
                if selector is not None:
                    selector.type(self.config.username, delay=250)
            if self.config.password:
                time.sleep(2)
                selector = page.wait_for_selector('input[name="pass"]')
                if selector is not None:
                    selector.type(self.config.password, delay=250)
            if self.config.username and self.config.password:
                time.sleep(2)
                # Facebook removed the <button name="login">: Enter submits the form
                page.keyboard.press("Enter")
        except KeyboardInterrupt:
            raise
        except Exception as e:
            if self.logger:
                self.logger.error(f"""{hilight("[Login]", "fail")} {e}""")

        # Facebook may ask for a CAPTCHA or a code first, which can take a while
        self.wait_for_login()
        self.save_session()

    def resume_session(self: "FacebookMarketplace") -> bool:
        """Whether the session saved by a previous run is still logged in.

        Its ``c_user`` cookie can outlive a session that Facebook has ended, so a page that
        requires the login tells.
        """
        assert self.page is not None
        if not self.has_login_cookie(self.page.context):
            return False
        self.goto_url(self.home_url)
        if not self.logged_in() or self.page.query_selector('input[name="pass"]') is not None:
            if self.logger:
                self.logger.info(
                    f"""{hilight("[Login]", "info")} The saved Facebook session has ended, logging in again."""
                )
            return False
        if self.logger:
            self.logger.info(
                f"""{hilight("[Login]", "succ")} Logged in to Facebook with the saved session."""
            )
        self.save_session()  # with the cookies Facebook has renewed
        return True

    def saved_session(self: "FacebookMarketplace") -> "StorageState | None":
        """The browser state saved by the last login with this account."""
        try:
            saved = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as e:
            if self.logger:
                self.logger.warning(
                    f"""{hilight("[Login]", "fail")} The saved Facebook session {SESSION_FILE} cannot be read ({e}), logging in again."""
                )
            self.discard_session()
            return None
        if (
            not isinstance(saved, dict)
            or saved.get("username") != self.config.username
            or not isinstance(saved.get("storage_state"), dict)
        ):
            return None  # another account's: replaced after this login
        return cast("StorageState", saved["storage_state"])

    def save_session(self: "FacebookMarketplace") -> None:
        """Save the browser state of this login for the next run, readable only by the user.

        A passive marketplace never does: the monitor keeps the saved session.
        """
        if self.passive:
            return
        assert self.page is not None
        tmp = None
        try:
            state = self.page.context.storage_state()
            SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
            # a new file of a unique name, created with mode 0600, never one planted there
            fd, tmp = tempfile.mkstemp(dir=SESSION_FILE.parent, prefix=SESSION_FILE.name)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"username": self.config.username, "storage_state": state}, f)
            os.replace(tmp, SESSION_FILE)  # another aimm never reads half a file
        except Exception as e:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
            if self.logger:
                self.logger.warning(
                    f"""{hilight("[Login]", "fail")} Could not save the Facebook session: {e}"""
                )

    def discard_session(self: "FacebookMarketplace") -> None:
        try:
            SESSION_FILE.unlink(missing_ok=True)
        except OSError:
            pass

    def has_login_cookie(self: "FacebookMarketplace", context: "BrowserContext") -> bool:
        return any(c.get("name") == "c_user" for c in context.cookies("https://www.facebook.com"))

    def on_login_page(self: "FacebookMarketplace") -> bool:
        """Whether Facebook is showing a login, CAPTCHA or verification page."""
        assert self.page is not None
        path = urlparse(self.page.url).path
        return any(part in path for part in LOGIN_PATHS)

    def logged_in(self: "FacebookMarketplace") -> bool:
        assert self.page is not None
        return self.has_login_cookie(self.page.context) and not self.on_login_page()

    def wait_for_login(self: "FacebookMarketplace") -> None:
        """Wait until the user has finished logging in to Facebook, for LOGIN_WAIT_LIMIT at most.

        Searching with a half-finished login only gets more pages redirected to the login page.
        Raises NotLoggedInError if the login is not done in time, or aimm stops meanwhile. A
        passive marketplace does not wait.
        """
        if self.logged_in():
            return
        if self.passive:
            raise self._refuse_login()
        page = self.page
        assert page is not None
        if self.logger:
            self.logger.warning(f"""{hilight("[Login]", "fail")} {self.login_hint()}""")
        started = reminded = time.monotonic()
        while not self.logged_in():
            if self._stopping():
                raise NotLoggedInError("aimm stopped before the Facebook login finished.")
            if time.monotonic() - started > LOGIN_WAIT_LIMIT:
                raise NotLoggedInError(
                    f"The Facebook login did not finish in {LOGIN_WAIT_LIMIT // 60} minutes; "
                    "aimm tries again at the next search."
                )
            page.wait_for_timeout(LOGIN_CHECK_EVERY * 1000)
            if time.monotonic() - reminded > LOGIN_REMINDER_EVERY:
                reminded = time.monotonic()
                # the login is taking long: suggest what helps with repeated CAPTCHAs
                if self.logger:
                    self.logger.warning(
                        f"""{hilight("[Login]", "fail")} {self.login_hint()} {LOGIN_TWO_FACTOR_TIP}"""
                    )
        if self.logger:
            self.logger.info(f"""{hilight("[Login]", "succ")} Logged in to Facebook.""")

    def login_hint(self: "FacebookMarketplace") -> str:
        """Where the user finishes logging in: it depends on where aimm runs."""
        waiting = (
            "Waiting for you to finish logging in to Facebook: aimm entered your username and "
            "password, and Facebook may ask for a CAPTCHA or a security code. "
        )
        view = f"the {browser_view.title} page of aimm's web UI (/{browser_view.path})"
        limit = (
            f"Searches start once you are logged in; aimm waits {LOGIN_WAIT_LIMIT // 60} minutes."
        )
        if os.environ.get("AIMM_DOCKER") == "1":
            return f"{waiting}Complete it on {view}. {limit}"
        return f"{waiting}Complete it in the browser window aimm opened, or on {view}. {limit}"

    def recover_login(self: "FacebookMarketplace") -> bool:
        """After a page failed: if Facebook logged aimm out, wait for the login; True to retry."""
        if self.page is None or not self.on_login_page():
            return False
        if self.passive:
            raise self._refuse_login()
        if self.logger:
            self.logger.warning(
                f"""{hilight("[Login]", "fail")} Facebook redirected to its login page."""
            )
        self.wait_for_login()
        self.save_session()
        return True

    def _ready(self: "FacebookMarketplace") -> "Page":
        """The page, logged in: log in first if there is no page yet."""
        if self.page is None:
            self.login()
        elif not self.logged_in():
            self.wait_for_login()
            self.save_session()
        assert self.page is not None
        return self.page

    # --- searching --------------------------------------------------------------------------

    def prepare_search(self: "FacebookMarketplace") -> None:
        """Log in (or resume the saved session) before the first search."""
        self._in_browser(self._ready)

    def set_search_radius(self: "FacebookMarketplace", radius: int) -> bool:
        """Set the radius saved on the Facebook account to the choice nearest ``radius``.

        Facebook ignores a radius in the search URL and searches with the radius saved on the
        account, which only its location dialog changes. ``radius`` is in the unit Facebook
        shows (miles in the US). True if the radius was changed, so the search must be
        reloaded; False if it already matched or could not be set.
        """
        assert self.page is not None
        dialog = FacebookLocationDialog(self.page, self.translator, self.logger)
        try:
            current = dialog.current_radius()
            if current is not None and current == nearest_radius(radius):
                return False
            dialog.open()
            chosen = dialog.choose_radius(radius)
            if radius_from_label(chosen) == current:
                dialog.close()
                return False
            dialog.apply()
            if self.logger:
                self.logger.info(
                    f"""{hilight("[Search]", "info")} Set the search radius to {chosen}"""
                    + (
                        f" (closest to radius={radius})"
                        if radius_from_label(chosen) != radius
                        else ""
                    )
                )
            return True
        except KeyboardInterrupt:
            raise
        except Exception as e:
            if self.logger:
                self.logger.warning(
                    f"""{hilight("[Search]", "fail")} Could not set the search radius to {radius}, searching with the radius saved on the Facebook account: {e}"""
                )
            dialog.close()
            return False

    def search_pages(
        self: "FacebookMarketplace", item_config: FacebookItemConfig
    ) -> List[SearchPage]:
        """The search pages of an item, one per city and search phrase, in search order.

        The options with a first and a later value follow the item's first search or later
        ones (``searched_count``).
        """
        options = []

        condition = resolve_option("condition", item_config, self.config)
        if condition:
            options.append(f"itemCondition={'%2C'.join(condition)}")

        date_listed = _first_or_later(
            resolve_option("date_listed", item_config, self.config), item_config
        )
        if date_listed and date_listed != DateListed.ANYTIME.value:
            options.append(f"daysSinceListed={date_listed}")

        delivery_method = _first_or_later(
            resolve_option("delivery_method", item_config, self.config), item_config
        )
        if delivery_method and delivery_method != DeliveryMethod.ALL.value:
            options.append(f"deliveryMethod={delivery_method}")

        availability = _first_or_later(
            resolve_option("availability", item_config, self.config), item_config
        )
        if availability and availability != Availability.ALL.value:
            options.append(f"availability={availability}")

        # `suggested` is Facebook's default and needs no parameter
        sort_by = resolve_option("sort_by", item_config, self.config)
        if sort_by and sort_by != SortBy.SUGGESTED.value:
            options.append(f"sortBy={SORT_BY_PARAM[sort_by]}")

        search_city = resolve_option("search_city", item_config, self.config) or []
        city_name = resolve_option("city_name", item_config, self.config)
        radiuses = resolve_option("radius", item_config, self.config)
        currencies = resolve_option("currency", item_config, self.config)
        max_price = resolve_option("max_price", item_config, self.config)
        min_price = resolve_option("min_price", item_config, self.config)
        category = resolve_option("category", item_config, self.config)

        pages: List[SearchPage] = []
        for city, cname, radius, currency in zip(
            search_city,
            repeat(None) if city_name is None else city_name,
            repeat(None) if radiuses is None else radiuses,
            repeat(None) if currencies is None else currencies,
            strict=False,
        ):
            # Facebook ignores a radius in the URL; set_search_radius sets it in the location
            # dialog
            city_options = list(options)
            free = category in (Category.FREE_STUFF.value, Category.FREE.value)
            if max_price and not free:
                city_options.append(f"maxPrice={_price(max_price, currency, self.logger)}")
            if min_price and not free:
                city_options.append(f"minPrice={_price(min_price, currency, self.logger)}")
            if category:
                city_options.append(f"category={category}")
            for phrase in item_config.search_phrases:
                pages.append(
                    SearchPage(
                        city=city,
                        city_name=cname,
                        radius=radius,
                        phrase=phrase,
                        url=f"https://www.facebook.com/marketplace/{city}/search?"
                        + "&".join([f"query={quote(phrase)}", *city_options]),
                    )
                )
        return pages

    def read_search_page(self: "FacebookMarketplace", search: SearchPage) -> List[Listing]:
        return self._in_browser(self._read_search_page, search)

    def _read_search_page(self: "FacebookMarketplace", search: SearchPage) -> List[Listing]:
        """Open a search page, with the item's radius, and read the listings it shows.

        The radius update, the reload and the reading happen in one ``search_slot``, so that
        another search in this process cannot change the account's radius in between.
        """
        self._ready()
        with search_slot(self.navigation_wait):
            listings = self._search(search)
            if not listings and self.recover_login():
                listings = self._search(search)
            return listings

    def _search(self: "FacebookMarketplace", search: SearchPage) -> List[Listing]:
        assert self.page is not None
        self.goto_url(search.url)
        if search.radius and self.set_search_radius(search.radius):
            self.goto_url(search.url)  # the results follow a new radius after a reload
        return FacebookSearchResultPage(self.page, self.translator, self.logger).get_listings()

    def get_listing_details(
        self: "FacebookMarketplace",
        post_url: str,
        item_config: FacebookItemConfig,
        price: str | None = None,
        title: str | None = None,
    ) -> Tuple[Listing, bool]:
        if not self.listing_id(post_url):
            raise ValueError(f"{post_url} is not a Facebook Marketplace listing.")
        details = Listing.from_cache(post_url, self.store)
        if (
            details is not None
            and details.seller_parsed
            and (price is None or details.price == price)
            and (title is None or details.title == title)
        ):
            # the same price and title: everything else is taken to be unchanged
            return details, True
        details = self._in_browser(self._read_listing, post_url)
        details.to_cache(post_url, self.store)
        return details, False

    def _read_listing(self: "FacebookMarketplace", post_url: str) -> Listing:
        page = self._ready()
        self.goto_url(post_url)
        details = parse_listing(page, post_url, self.translator, self.logger)
        if details is None and self.recover_login():
            self.goto_url(post_url)
            details = parse_listing(page, post_url, self.translator, self.logger)
        if details is None and self.on_login_page():
            raise ValueError(f"Facebook showed its login page instead of listing {post_url}.")
        if details is None:
            raise ValueError(
                f"Failed to get item details of listing {post_url}. The listing might be "
                "missing key information (e.g. seller) or not in English: if Facebook shows "
                f"your pages in another language, set language in [marketplace.{self.name}] "
                "to a [translation.*] section."
            )
        return details

    def read_seller_profile(
        self: "FacebookMarketplace", seller_id: str, item_config: FacebookItemConfig | None = None
    ) -> Seller:
        """Open the seller's Marketplace profile and read it."""
        return self._in_browser(self._read_seller_profile, seller_id)

    def _read_seller_profile(self: "FacebookMarketplace", seller_id: str) -> Seller:
        page = self._ready()
        self.goto_url(self.seller_url(seller_id))
        return FacebookSellerProfilePage(page, self.translator, self.logger).parse(seller_id)

    # --- whether listings sold --------------------------------------------------------------

    def check_status(
        self: "FacebookMarketplace", records: List[EvaluationRecord], as_of: float | None = None
    ) -> int:
        """Open each listing's page and set whether it is sold, pending or available.

        Sets ``state`` and ``checked`` on the records; the engine saves them. Nothing is
        opened before the browser has a page (no search has run yet). A page that cannot be
        read leaves the record as it was.
        """
        if self.page is None:
            return 0
        return self._in_browser(self._check_status, records)

    def _check_status(self: "FacebookMarketplace", records: List[EvaluationRecord]) -> int:
        read = 0
        opened = 0
        for record in records:
            if self._stopping() or self.page is None:
                break
            if opened:
                time.sleep(STATUS_CHECK_DELAY)
            opened += 1
            try:
                self.goto_url(record.url)
                details = parse_listing(self.page, record.url, self.translator, self.logger)
                if details is None and self.recover_login():
                    self.goto_url(record.url)
                    details = parse_listing(self.page, record.url, self.translator, self.logger)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                if self.logger:
                    self.logger.debug(f"{hilight('[Status]', 'fail')} {record.url}: {e}")
                continue
            if details is None:
                if self.logger:
                    self.logger.debug(
                        f"{hilight('[Status]', 'fail')} Could not read {record.url}; keeping its status."
                    )
                continue
            record.state, _ = listing_state(details.title, self.translator)
            record.checked = self.store.now() if self.store is not None else time.time()
            read += 1
            if self.logger:
                self.logger.info(
                    f"""{hilight("[Status]", "info")} {record.title}: {record.state}"""
                )
        return read
