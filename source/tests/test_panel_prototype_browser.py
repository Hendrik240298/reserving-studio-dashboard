"""Independent browser acceptance tests for the full Panel comparison slice."""

from __future__ import annotations

import os
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import product
from pathlib import Path
from threading import Thread

import pytest
from dashboard.blocks import TrackerPanel
from panel_dashboard.demo import build_demo_definition, export_demo
from panel_dashboard.renderer import TriangleTable
from playwright.sync_api import sync_playwright

DEEP_HELPER = """() => {
 window.qaDeep = function(root, selector) {
   const result = [...root.querySelectorAll(selector)];
   for (const node of root.querySelectorAll('*'))
     if (node.shadowRoot) result.push(...qaDeep(node.shadowRoot, selector));
   return result;
 };
 window.qaPlot = () => qaDeep(document, '.js-plotly-plot')[0];
} """


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    return export_demo(tmp_path_factory.mktemp("panel-browser") / "dashboard.html")


@contextmanager
def browser_page(offline=True, viewport=None, device_scale_factor=1):
    os.environ.setdefault(
        "PLAYWRIGHT_BROWSERS_PATH",
        str(Path(__file__).parents[2] / ".venv-panel" / "browsers"),
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            offline=offline,
            viewport=viewport or {"width": 1920, "height": 1080},
            device_scale_factor=device_scale_factor,
        )
        page = context.new_page()
        errors, remote = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: (
                remote.append(request.url)
                if request.url.startswith(("http://", "https://"))
                else None
            ),
        )
        try:
            yield page, errors, remote
        finally:
            context.close()
            browser.close()


def ready(page, url):
    page.goto(url)
    page.locator("select").nth(0).wait_for()
    page.evaluate(DEEP_HELPER)
    page.wait_for_function("qaPlot()?.data?.length === 7")


def test_desktop_sidebar_navigation_preserves_analytical_state_offline(artifact):
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        sidebar = page.locator(".pd-app-sidebar")
        assert sidebar.count() == 1, "The application needs a persistent sidebar"
        sidebar.wait_for(state="visible")
        assert sidebar.get_by_text("reserving-studio", exact=True).is_visible()
        assert sidebar.get_by_text("Synthetic Motor Portfolio", exact=True).is_visible()
        page.locator("select").nth(0).select_option("2024")
        page.locator("select").nth(2).select_option("EUR Absolute")
        sidebar.get_by_role("button", name="Triangle data", exact=True).click()
        page.locator('table[aria-label="Incremental incurred"]').wait_for(
            state="visible"
        )
        sidebar.get_by_role("button", name="Incurred tracker", exact=True).click()
        page.wait_for_function(
            "qaPlot().clientWidth > 0 && qaPlot().data[2].opacity === 1 && "
            "qaPlot().layout.yaxis.tickformat === ',.0f'"
        )
        assert page.locator("select").nth(0).input_value() == "2024"
        assert not errors
        assert not remote


def test_sidebar_can_collapse_and_reopen_after_window_resize(artifact):
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        toggle = page.locator(".pd-nav-toggle button")
        assert toggle.count() == 1, "Navigation must be reopenable without a server"
        sidebar = page.locator(".pd-app-sidebar")
        toggle.click()
        sidebar.wait_for(state="hidden")
        page.locator("select").nth(0).select_option("2023")
        page.set_viewport_size({"width": 600, "height": 900})
        toggle.click()
        sidebar.wait_for(state="visible")
        sidebar.get_by_role("button", name="Triangle data", exact=True).click()
        page.locator('table[aria-label="Incremental incurred"]').wait_for(
            state="visible"
        )
        sidebar.get_by_role("button", name="Incurred tracker", exact=True).click()
        page.wait_for_function("qaPlot().data[1].opacity === 1")
        assert page.locator("select").nth(0).input_value() == "2023"
        page.set_viewport_size({"width": 1920, "height": 1080})
        toggle.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        assert (
            toggle.evaluate("button => getComputedStyle(button).outlineStyle") != "none"
        )
        page.wait_for_function(
            "document.documentElement.scrollWidth <= innerWidth && "
            "qaPlot()._fullLayout.width <= qaPlot().clientWidth + 24"
        )
        assert not errors
        assert not remote


def test_tracker_is_first_screen_with_context_available_in_details(artifact):
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        chart = page.evaluate("qaPlot().getBoundingClientRect().toJSON()")
        assert chart["top"] < 260, (
            "Context and headline cards must not bury the tracker"
        )
        assert chart["bottom"] <= 1060, "The chart should fit on the first 1080p screen"
        page.locator(".pd-app-nav").get_by_role(
            "button", name="Details", exact=True
        ).click()
        page.get_by_text("Snapshot context", exact=True).wait_for(state="visible")
        assert page.get_by_text("2026-06-30", exact=True).is_visible()
        assert page.get_by_text("12,400,000", exact=True).is_visible()
        assert page.get_by_text("18,000,000", exact=True).is_visible()
        assert page.get_by_text("5,600,000", exact=True).is_visible()
        assert page.get_by_text("64.3%", exact=True).is_visible()
        assert page.get_by_text("Synthetic comparison fixture", exact=True).is_visible()
        page.locator(".pd-app-nav").get_by_role(
            "button", name="Incurred tracker", exact=True
        ).click()
        page.wait_for_function("qaPlot().clientWidth > 0")
        assert not errors
        assert not remote


def test_uwy_navigator_shows_comparable_evidence_for_every_year(artifact):
    tracker = next(
        block
        for block in build_demo_definition().tabs[0].blocks
        if isinstance(block, TrackerPanel)
    )
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        labels = page.locator("button.uwy-row")
        assert labels.count() == len(tracker.rows)
        for index, row in enumerate(tracker.rows):
            text = labels.nth(index).inner_text()
            assert row.uwy in text
            assert f"{row.primary_value:,.0f}" in text, (
                "Show more than a bare year list"
            )
            assert f"{row.ratio:.1%}" in text
        assert not errors
        assert not remote


def test_narrow_navigation_stays_compact_and_touchable(artifact):
    with browser_page(viewport={"width": 600, "height": 900}) as (page, errors, remote):
        ready(page, artifact.as_uri())
        sidebar = page.locator(".pd-app-sidebar")
        assert sidebar.bounding_box()["height"] <= 250, (
            "Narrow navigation must not dominate the screen"
        )
        buttons = sidebar.get_by_role("button")
        assert buttons.count() == 3
        for index in range(buttons.count()):
            bounds = buttons.nth(index).bounding_box()
            assert bounds["height"] >= 44 and bounds["width"] >= 44
        assert not errors
        assert not remote


@pytest.mark.parametrize("width,height", [(1920, 1080), (600, 900)])
def test_navigation_toggle_does_not_cover_page_description(artifact, width, height):
    with browser_page(viewport={"width": width, "height": height}) as (
        page,
        errors,
        remote,
    ):
        ready(page, artifact.as_uri())
        toggle = page.locator(".pd-nav-toggle button").bounding_box()
        description = (
            page.locator(".pd-heading p").filter(visible=True).first.bounding_box()
        )
        assert toggle["y"] + toggle["height"] <= description["y"]
        assert not errors
        assert not remote


@pytest.mark.parametrize("width", [721, 760, 788, 800, 804, 819, 820, 821])
def test_sidebar_breakpoint_never_buries_navigation_and_tracker(artifact, width):
    with browser_page(viewport={"width": width, "height": 900}) as (
        page,
        errors,
        remote,
    ):
        ready(page, artifact.as_uri())
        toggle = page.locator(".pd-nav-toggle button")
        assert toggle.bounding_box()["y"] < 350, (
            "Do not wrap main content below a full-height sidebar"
        )
        assert page.evaluate("qaPlot().getBoundingClientRect().top") < 650
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("select").nth(0).select_option("2024")
        for resized_width in [1920, width]:
            page.set_viewport_size({"width": resized_width, "height": 900})
            page.wait_for_function(
                "document.documentElement.scrollWidth <= innerWidth && "
                "qaPlot()._fullLayout.width <= qaPlot().clientWidth + 24"
            )
            assert page.locator("select").nth(0).input_value() == "2024"
        assert not errors
        assert not remote


def test_all_sixty_embedded_states_and_navigator_are_correct_offline(artifact):
    definition = build_demo_definition()
    tracker = next(
        block for block in definition.tabs[0].blocks if isinstance(block, TrackerPanel)
    )
    triangle = next(
        block for block in definition.tabs[1].blocks if isinstance(block, TriangleTable)
    )
    states = {state.key: state for state in tracker.figure_states}
    combinations = []
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        for variant in ("Incremental", "Cumulative"):
            page.locator(".pd-app-nav").get_by_role(
                "button", name="Triangle data", exact=True
            ).click()
            page.locator("select").nth(3).select_option(variant)
            table = (
                triangle.incremental
                if variant == "Incremental"
                else triangle.cumulative
            )
            expected_cell = str(table.rows[0]["12"])
            page.wait_for_function(
                "args => qaDeep(document, 'table').find(t=>t.getAttribute('aria-label')===args.title).tBodies[0].rows[0].cells[1].dataset.value === args.value",
                arg={"title": table.title, "value": expected_cell},
            )
            page.locator(".pd-app-nav").get_by_role(
                "button", name="Incurred tracker", exact=True
            ).click()
            for year, interval, mode in product(
                [str(row.uwy) for row in tracker.rows],
                ["95%", "66.7%", "50%"],
                ["% Relative", "EUR Absolute"],
            ):
                page.locator("select").nth(0).select_option(year)
                page.locator("select").nth(1).select_option(interval)
                page.locator("select").nth(2).select_option(mode)
                state = states[f"alpha={interval}|view={mode}"]
                index = state.trace_indices[year]
                expected = [
                    value for value in state.figure.data[index].y if value is not None
                ][-1]
                page.wait_for_function(
                    """expected => {
                      const plot=qaPlot(), trace=plot.data[expected.index];
                      const values=Array.from(trace.y).filter(value => value!==null && value!==undefined);
                      const checked=qaDeep(document,'button.uwy-row[aria-pressed="true"]')[0]?.dataset.uwy;
                      return trace.opacity===1 && Math.abs(values.at(-1)-expected.y)<0.000001
                        && plot.data[5].name===expected.band && checked===expected.year
                        && plot.layout.yaxis.title.text===expected.axisTitle
                        && plot.layout.yaxis.tickformat===expected.axisFormat;
                    }""",
                    arg={
                        "index": index,
                        "y": expected,
                        "band": f"{interval} illustrative interval",
                        "year": year,
                        "axisTitle": state.figure.layout.yaxis.title.text,
                        "axisFormat": state.figure.layout.yaxis.tickformat,
                    },
                )
                combinations.append((variant, year, interval, mode))
        assert len(set(combinations)) == 60
        page.locator('button.uwy-row[data-uwy="2023"]').click()
        page.wait_for_function("qaDeep(document,'select')[0].value === '2023'")
        assert not errors
        assert not remote


def test_numeric_table_sorting_announces_order_and_preserves_unknowns(artifact):
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        table = page.locator('table[aria-label="Reserving bridge · EUR"]')
        page.locator(".pd-app-nav").get_by_role(
            "button", name="Details", exact=True
        ).click()
        table.get_by_role("button", name="IBNR", exact=True).click()
        values = table.locator("tbody tr").evaluate_all(
            "rows=>rows.map(row=>Number(row.cells[3].dataset.value))"
        )
        assert values == sorted(values)
        assert table.locator("th").nth(3).get_attribute("aria-sort") == "ascending"
        table.get_by_role("button", name="IBNR", exact=True).click()
        values = table.locator("tbody tr").evaluate_all(
            "rows=>rows.map(row=>Number(row.cells[3].dataset.value))"
        )
        assert values == sorted(values, reverse=True)
        assert table.locator("th").nth(3).get_attribute("aria-sort") == "descending"
        page.locator(".pd-app-nav").get_by_role(
            "button", name="Triangle data", exact=True
        ).click()
        triangle = page.locator('table[aria-label="Incremental incurred"]')
        assert triangle.locator('td[data-value=""]').count() == 10
        assert not errors
        assert not remote


@pytest.mark.parametrize(
    "width,height,density",
    [
        (1920, 1080, 1),
        (2560, 1440, 1),
        (3840, 2160, 1),
        (1920, 1080, 2),
        (960, 540, 2),
        (600, 900, 1),
    ],
)
def test_layout_navigation_and_focus_remain_usable(artifact, width, height, density):
    with browser_page(
        viewport={"width": width, "height": height}, device_scale_factor=density
    ) as (page, errors, remote):
        ready(page, artifact.as_uri())
        page.wait_for_function("qaPlot().clientWidth > 0")
        dimensions = page.evaluate("""() => ({
            chartWidth:qaPlot().clientWidth, chartHeight:qaPlot().clientHeight,
            pageWidth:document.documentElement.scrollWidth, viewport:innerWidth
        })""")
        assert dimensions["pageWidth"] <= width
        assert 250 <= dimensions["chartWidth"] <= width
        assert dimensions["chartHeight"] >= 440
        page.locator("select").nth(0).focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        focused = (
            page.locator("select")
            .nth(0)
            .evaluate(
                "element => ({active:element.getRootNode().activeElement===element, outline:getComputedStyle(element).outlineStyle})"
            )
        )
        assert focused["active"]
        assert focused["outline"] != "none"
        page.locator(".pd-app-nav").get_by_role(
            "button", name="Triangle data", exact=True
        ).click()
        page.locator("select").nth(3).select_option("Cumulative")
        page.locator('table[aria-label="Cumulative incurred"]').wait_for(
            state="visible"
        )
        assert not errors
        assert not remote


def test_existing_page_resizes_chart_without_page_overflow(artifact):
    with browser_page() as (page, errors, remote):
        ready(page, artifact.as_uri())
        for width, height in [(600, 900), (1920, 1080), (2560, 1440), (3840, 2160)]:
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_function(
                "document.documentElement.scrollWidth <= innerWidth && "
                "qaPlot()._fullLayout.width <= qaPlot().clientWidth + 24",
                timeout=5000,
            )
        assert not errors
        assert not remote


def test_same_export_operates_over_loopback_http_without_external_requests(artifact):
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(QuietHandler, directory=str(artifact.parent))
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        with browser_page(offline=False) as (page, errors, remote):
            page.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith(origin + "/")
                    else route.abort()
                ),
            )
            ready(page, origin + "/" + artifact.name)
            page.locator("select").nth(2).select_option("EUR Absolute")
            page.wait_for_function(
                "qaPlot().layout.yaxis.title.text === 'Cumulative incurred · EUR'"
            )
            assert not errors
            assert all(url.startswith(origin + "/") for url in remote)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
