"""Live Dash acceptance. Temporary loopback servers are always shut down."""

import json
import os
import re
import threading
from contextlib import contextmanager
from itertools import product
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

ROOT = Path(__file__).parents[2]
EVIDENCE = ROOT / "build/review/dash-mvp/browser"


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
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    if "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
        existing = ROOT / ".venv-panel/browsers"
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(
            existing if existing.exists() else ROOT / ".venv-dash/browsers"
        )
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
    from dash_dashboard.aio import ViewAIO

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


def test_workbench_live_all_tracker_choices_and_native_table_variants():
    from dash_dashboard import View
    from dash_examples.workbench import build_dashboard, create_demo_app

    definition = build_dashboard()
    views = [p.blocks[0] for p in definition.pages[-2:]]
    assert all(isinstance(v, View) for v in views)
    counts = {}
    with browser(create_demo_app()) as (page, context, url, errors, remote):
        for destination, view in zip(definition.pages[-2:], views, strict=True):
            section = navigate(page, destination.label)
            scope = section.locator(".da-view")
            plot = scope.locator(".js-plotly-plot")
            plot.wait_for()
            count = 0
            for values in product(*(c.options for c in view.controls)):
                choices = dict(zip((c.key for c in view.controls), values, strict=True))
                for key, value in choices.items():
                    choose(page, scope, key, value)
                expected = view.provider(choices, {})
                source = next(b.figure for b in expected.blocks if hasattr(b, "figure"))
                expected_y = [list(t.y) for t in source.data]
                page.wait_for_function(
                    "(args)=>{const p=document.querySelector(args[0]);return p && p.data && JSON.stringify(p.data.map(t=>Array.from(t.y)))===JSON.stringify(args[1]);}",
                    arg=[".da-page:not([hidden]) .js-plotly-plot", expected_y],
                )
                expect(
                    scope.locator('.da-uwy-row[aria-pressed="true"]')
                ).to_have_attribute("data-uwy", choices["uwy"])
                assert plot.evaluate("(p)=>Array.from(p.data[0].x)") == list(
                    range(3, 121, 3)
                )
                count += 1
            counts[view.id] = count
            scope.locator('.da-uwy-row[data-uwy="2017"]').click()
            expect(scope.locator('.da-uwy-row[aria-pressed="true"]')).to_have_attribute(
                "data-uwy", "2017"
            )
        assert sorted(counts.values()) == [40, 60]
        section = navigate(page, "Triangle Data")
        scope = section.locator(".da-view")
        triangle_view = definition.pages[1].blocks[0]
        for values in product(*(c.options for c in triangle_view.controls)):
            choices = dict(
                zip((c.key for c in triangle_view.controls), values, strict=True)
            )
            for key, value in choices.items():
                choose(page, scope, key, value)
            result = triangle_view.provider(choices, {})
            surface = result.blocks[0]
            expect(scope.get_by_role("table", name=surface.table.title)).to_be_visible()
            actual = scope.locator("tbody tr").evaluate_all(
                "rows=>rows.map(r=>Array.from(r.cells).map(c=>c.dataset.value))"
            )
            expected = [
                [
                    str(row.get(c.key)) if row.get(c.key) is not None else ""
                    for c in surface.table.columns
                ]
                for row in surface.table.rows
            ]
            assert actual == expected
        section = navigate(page, "Claims Overview")
        scope = section.locator(".da-view")
        claim_view = definition.pages[5].blocks[0]
        for choice in claim_view.controls[0].options:
            choose(page, scope, "claims_set", choice)
            expected = claim_view.provider({"claims_set": choice}, {}).blocks[0].table
            expect(
                scope.get_by_role("heading", name=expected.title, exact=True)
            ).to_be_visible()
            expect(
                scope.locator('.ag-row[row-index="0"] .ag-cell[col-id="claim_id"]')
            ).to_have_text(expected.rows[0]["claim_id"])
        navigate(page, "Reserving Results")
        grid = page.locator(".da-page:not([hidden]) .ag-root")
        grid.wait_for()
        header = grid.locator('.ag-header-cell[col-id="uwy"]')
        header.locator(".ag-header-cell-label").click()
        expect(header).to_have_attribute("aria-sort", "ascending")
        header.locator(".ag-header-cell-label").click()
        expect(header).to_have_attribute("aria-sort", "descending")
        expect(
            grid.locator('.ag-row[row-index="0"] .ag-cell[col-id="uwy"]')
        ).to_have_text("2026")
        (EVIDENCE / "live-state-counts.json").write_text(json.dumps(counts, indent=2))


@pytest.mark.parametrize("width,height", [(600, 1080), (1920, 1080), (3840, 2160)])
def test_responsive_sidebar_charts_focus_and_screenshots(width, height):
    from dash_examples.workbench import create_demo_app

    with browser(create_demo_app(), (width, height)) as (
        page,
        context,
        url,
        errors,
        remote,
    ):
        for label in (
            "Triangle Analysis",
            "Emergence Patterns",
            "Incurred Tracker",
            "Premium Tracker",
        ):
            section = navigate(page, label)
            plot = section.locator(".js-plotly-plot")
            plot.wait_for()
            page.wait_for_function(
                "(selector)=>{const p=document.querySelector(selector);return p && p._fullLayout && p.clientWidth>200;}",
                arg=".da-page:not([hidden]) .js-plotly-plot",
            )
            page.wait_for_function(
                '(()=>{const p=document.querySelector(".da-page:not([hidden]) .js-plotly-plot");return p && Math.abs(p._fullLayout.width-p.clientWidth)<=2 && Math.abs(p._fullLayout.height-p.clientHeight)<=2})()',
                timeout=3000,
            )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            geometry = plot.evaluate(
                '(p)=>{const b=p.getBoundingClientRect(),m=p.querySelector(".modebar").getBoundingClientRect();return {plot:b.toJSON(),paperTop:b.top+p._fullLayout._size.t,modebarBottom:m.bottom};}'
            )
            sizing = plot.evaluate(
                "(p)=>({container:p.clientWidth,figure:p._fullLayout.width,height:p.clientHeight,figureHeight:p._fullLayout.height})"
            )
            assert abs(sizing["container"] - sizing["figure"]) <= 2, sizing
            assert (
                sizing["height"] >= 500
                if "Tracker" in label
                else sizing["height"] >= 440
            ), sizing
            assert geometry["modebarBottom"] <= geometry["paperTop"]
            buttons = plot.locator(".modebar-btn")
            for i in range(buttons.count()):
                button = buttons.nth(i)
                button.focus()
                page.keyboard.press("Tab")
                page.keyboard.press("Shift+Tab")
                focus = button.evaluate(
                    '(e)=>({visible:e.matches(":focus-visible"),width:parseFloat(getComputedStyle(e).outlineWidth),color:getComputedStyle(e).outlineColor})'
                )
                assert (
                    focus["visible"]
                    and focus["width"] >= 2
                    and focus["color"] == "rgb(22, 131, 91)"
                ), focus
            slug = label.lower().replace(" ", "-")
            page.screenshot(path=str(EVIDENCE / f"{width}-{slug}.png"), full_page=True)
        page.locator(".da-skip-link").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#da-main")).to_be_focused()
        expect(page.locator(".da-page:not([hidden]) h1")).to_have_text(
            "Premium Tracker"
        )
        page.get_by_role("button", name="Collapse navigation", exact=True).click()
        expect(
            page.get_by_role("button", name="Open navigation", exact=True)
        ).to_be_visible()
        page.set_viewport_size({"width": max(600, width - 300), "height": height})
        page.wait_for_function(
            '(()=>{const p=document.querySelector(".da-page:not([hidden]) .js-plotly-plot");return Math.abs(p._fullLayout.width-p.clientWidth)<=2})()',
            timeout=3000,
        )
        page.get_by_role("button", name="Open navigation", exact=True).click()
        page.wait_for_function(
            '(()=>{const p=document.querySelector(".da-page:not([hidden]) .js-plotly-plot");return Math.abs(p._fullLayout.width-p.clientWidth)<=2})()',
            timeout=3000,
        )
        navigate(page, "Details")
        # Native hidden pages must not leak focusable controls into Tab traversal.
        for _ in range(30):
            page.keyboard.press("Tab")
            assert not page.evaluate(
                '!!document.activeElement.closest(".da-page[hidden]")'
            )
        page.set_viewport_size({"width": width, "height": height})
        section = navigate(page, "Triangle Data")
        expect(section.locator("tbody tr")).to_have_count(10)
        page.screenshot(
            path=str(EVIDENCE / f"{width}-triangle-data.png"), full_page=True
        )
        section = navigate(page, "Reserving Results")
        section.locator(".ag-root").wait_for()
        page.screenshot(
            path=str(EVIDENCE / f"{width}-reserving-results.png"), full_page=True
        )


def test_calculation_workflow_preserves_choices_errors_and_browser_isolation():
    from dash_examples.studio import calculate_sensitivity, create_demo_app

    calls = []

    def calculate(values):
        calls.append(dict(values))
        if values["ultimate_multiplier"] == 1.3:
            raise RuntimeError("PRIVATE backend exception detail")
        return calculate_sensitivity(values)

    with browser(create_demo_app(calculate=calculate)) as (
        page,
        context,
        url,
        errors,
        remote,
    ):
        metric = (
            page.locator(".da-metric")
            .filter(has=page.get_by_text("Selected ultimate · EUR", exact=True))
            .locator("strong")
        )
        expect(metric).to_be_visible()
        initial = metric.inner_text()
        second = context.new_page()
        second.goto(url)
        second_metric = (
            second.locator(".da-metric")
            .filter(has=second.get_by_text("Selected ultimate · EUR", exact=True))
            .locator("strong")
        )
        expect(second_metric).to_have_text(initial)
        results = page.locator(".da-view").filter(
            has=page.get_by_role("heading", name="Selected results", exact=True)
        )
        tracker = page.locator(".da-view").filter(
            has=page.get_by_role("heading", name="Sensitivity emergence", exact=True)
        )
        choose(page, results, "presentation", "By UWY")
        expect(results.locator(".ag-root")).to_be_visible()
        choose(page, results, "presentation", "Summary")
        choose(page, tracker, "uwy", "2025")
        expect(tracker.locator('.da-uwy-row[aria-pressed="true"]')).to_have_attribute(
            "data-uwy", "2025"
        )
        field = page.get_by_label("Selected ultimate multiplier", exact=True)
        field.fill("1.1")
        field.press("Tab")
        expect(page.locator("#da-calculation-dirty")).to_contain_text(
            "Unapplied changes"
        )
        assert calls == []
        page.get_by_role("button", name="Calculate", exact=True).click()
        expect(page.locator("#da-calculation-status")).to_have_text(
            "Calculation 1 applied."
        )
        expected = f"{sum(r['ultimate'] for r in calculate_sensitivity({'ultimate_multiplier': 1.1})['rows']):,.0f}"
        expect(metric).to_have_text(expected)
        expect(second_metric).to_have_text(initial)
        expect(tracker.locator('.da-uwy-row[aria-pressed="true"]')).to_have_attribute(
            "data-uwy", "2025"
        )
        assert calls == [{"ultimate_multiplier": 1.1}]
        field.fill("1.3")
        field.press("Tab")
        page.get_by_role("button", name="Calculate", exact=True).click()
        expect(page.locator("#da-calculation-error")).to_contain_text(
            "Previous results are unchanged"
        )
        assert "PRIVATE" not in page.locator("#da-calculation-error").inner_text()
        expect(metric).to_have_text(expected)
        expect(page.locator("#da-calculation-status")).to_have_text(
            "Calculation 1 applied."
        )
        field.fill("1.2")
        field.press("Tab")
        page.get_by_role("button", name="Calculate", exact=True).click()
        expect(page.locator("#da-calculation-status")).to_have_text(
            "Calculation 2 applied."
        )
        expect(page.locator("#da-calculation-error")).to_be_empty()
        expect(second_metric).to_have_text(initial)
        page.screenshot(path=str(EVIDENCE / "1920-studio-workflow.png"), full_page=True)
        assert [c["ultimate_multiplier"] for c in calls] == [1.1, 1.3, 1.2]


def test_weighted_grid_preserves_declared_desktop_ratio_and_stacks_narrow():
    from dash_dashboard import Dashboard, Grid, Page, TextBlock, create_app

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
