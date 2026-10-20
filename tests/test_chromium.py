"""With a real Chromium, offline: skipped where Playwright's Chromium cannot be launched.

The engine calls the marketplace from several worker threads; Playwright's sync API works only
on the thread that started it, so ThreadedSharedBrowser keeps it on one.
"""

from __future__ import annotations

import atexit
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from aimm_browser import shared_browser as shared

from aimm_facebook import FacebookMarketplace, ThreadedSharedBrowser
from aimm_facebook.pages import FacebookPage


class _Headless(ThreadedSharedBrowser):
    headless = True


def test_pages_are_read_from_any_worker_thread() -> None:
    resource = _Headless()
    try:
        try:
            context = resource.context()
        except Exception as e:
            pytest.skip(f"Chromium cannot be launched: {e}")
        # nothing leaves the machine; the context, too, is used only on the browser's thread
        resource.run(context.route, "**/*", lambda route: route.abort())

        def read(text: str) -> Any:
            page = context.new_page()
            page.set_content(f"<h1>{text}</h1>")
            heading = FacebookPage(page).page.text_content("h1")
            page.close()
            return heading

        # as the engine does: calls from worker threads other than the browser's
        with ThreadPoolExecutor(max_workers=3) as workers:
            found = list(workers.map(lambda t: resource.run(read, t), ["a", "b", "c"]))
        assert found == ["a", "b", "c"]
        assert resource.context() is context  # launched once
    finally:
        resource.stop()
        atexit.unregister(shared._unpublish)
    assert not resource.running


def test_the_marketplace_opens_its_page_on_the_browsers_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ai_marketplace_monitor.plugins import ResourcePool

    monkeypatch.setattr(FacebookMarketplace, "resources", classmethod(lambda cls: (_Headless,)))
    pool = ResourcePool()
    m = FacebookMarketplace("facebook")
    pool.provide(m)
    resource = pool.get(_Headless)
    try:
        try:
            resource.context()
        except Exception as e:
            pytest.skip(f"Chromium cannot be launched: {e}")

        def open_blank() -> str:
            page = m.create_page()
            page.set_content("<p>hello</p>")
            return str(page.text_content("p"))

        with ThreadPoolExecutor(max_workers=2) as workers:
            assert list(workers.map(lambda _: m._in_browser(open_blank), range(2))) == [
                "hello",
                "hello",
            ]
    finally:
        pool.stop_all()
        atexit.unregister(shared._unpublish)
