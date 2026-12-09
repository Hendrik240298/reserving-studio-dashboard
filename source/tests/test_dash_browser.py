"""Live Dash acceptance. Temporary loopback servers are always shut down."""

import json
import re
import threading
from contextlib import contextmanager

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


@contextmanager
def live_app(app):
    server = make_server("127.0.0.1", 0, app.server, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive()


@contextmanager
def browser(app, size=(1920, 1080)):
    with live_app(app) as url, sync_playwright() as driver:
        chromium = driver.chromium.launch(headless=True, args=["--no-sandbox"])
        context = chromium.new_context(viewport={"width": size[0], "height": size[1]})
        page = context.new_page()
        errors = []
        remote = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )

        def route(request):
            if request.request.url.startswith(
                url + "/"
            ) or request.request.url.startswith("data:"):
                request.continue_()
            else:
                remote.append(request.request.url)
                request.abort()

        context.route("**/*", route)
        page.goto(url)
        page.locator(".da-sidebar").wait_for()
        try:
            yield page, context, url, errors, remote
            assert not errors, errors
            assert not remote, remote
        finally:
            context.close()
            chromium.close()


def navigate(page, label):
    page.get_by_role("link", name=label, exact=True).click()
    expect(page.locator(".da-page:not([hidden]) h1")).to_have_text(label)
    return page.locator(".da-page:not([hidden])")


def choose(page, scope, key, value):
    # Public AIO identifiers, not brittle generated React class names.
    from reserving_studio_dashboard.aio import ViewAIO

    root = json.loads(scope.get_attribute("id"))
    identifier = ViewAIO.ids.control(root["aio_id"], key)
    encoded = json.dumps(identifier, sort_keys=True, separators=(",", ":"))
    control = page.locator("[id=" + json.dumps(encoded) + "]")
    if control.evaluate("(e)=>e.tagName") == "SELECT":
        control.select_option(value)
    else:
        page.keyboard.press("Escape")
        control.click()
        page.get_by_role(
            "option", name=re.compile(r"(^|:\s)" + re.escape(value) + r"$")
        ).click()


def test_weighted_grid_preserves_declared_desktop_ratio_and_stacks_narrow():
    from reserving_studio_dashboard import Dashboard, Grid, Page, TextBlock, create_app

    spec = Dashboard(
        "Layout",
        "Segment",
        (
            Page(
                "overview",
                "Overview",
                (
                    Grid(
                        (TextBlock("First", ("A",)), TextBlock("Second", ("B",))),
                        (60, 40),
                    ),
                ),
            ),
        ),
    )
    with browser(create_app(spec)) as (page, context, url, errors, remote):
        children = page.locator(".da-grid > div")
        boxes = children.evaluate_all(
            "nodes=>nodes.map(e=>e.getBoundingClientRect().toJSON())"
        )
        assert abs(boxes[0]["width"] / boxes[1]["width"] - 1.5) < 0.02, boxes
        page.set_viewport_size({"width": 600, "height": 1080})
        page.wait_for_function(
            '(()=>{const e=document.querySelector(".da-grid").children;return e[1].getBoundingClientRect().top>=e[0].getBoundingClientRect().bottom})()'
        )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
