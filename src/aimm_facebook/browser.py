"""aimm-browser's shared Chromium, driven from one thread of its own.

Playwright's sync API objects belong to the thread that made them, but the engine calls a
marketplace in whichever worker thread is free. So the browser lives on a thread of its own:
``run`` calls a function there, and Facebook's methods that open pages run through it
(``FacebookMarketplace._in_browser``). Chromium is launched, and closed, on that thread too.

It is aimm-browser's resource (it has its name), so every marketplace of a run that asks for
the shared browser gets this one.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any, Callable, TypeVar

from aimm_browser import SharedBrowser

if TYPE_CHECKING:
    from playwright.sync_api import BrowserContext, ProxySettings

T = TypeVar("T")


class ThreadedSharedBrowser(SharedBrowser):
    """The shared Chromium, used only from its own thread."""

    def __init__(self: "ThreadedSharedBrowser") -> None:
        super().__init__()
        self._thread: int | None = None
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="aimm-browser", initializer=self._mark
        )
        # set when the run stops, so that a wait for a login ends
        self.stopping = threading.Event()

    def _mark(self: "ThreadedSharedBrowser") -> None:
        self._thread = threading.get_ident()

    def run(self: "ThreadedSharedBrowser", fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Call ``fn`` on the browser's thread, and return what it returns."""
        if threading.get_ident() == self._thread:
            return fn(*args, **kwargs)
        return self._executor.submit(fn, *args, **kwargs).result()

    def context(
        self: "ThreadedSharedBrowser", proxy: "ProxySettings | None" = None
    ) -> "BrowserContext":
        return self.run(super().context, proxy)

    def stop(self: "ThreadedSharedBrowser") -> None:
        """Close Chromium on its thread, then end the thread."""
        self.stopping.set()
        try:
            self.run(super().stop)
        finally:
            self._executor.shutdown(wait=False)
