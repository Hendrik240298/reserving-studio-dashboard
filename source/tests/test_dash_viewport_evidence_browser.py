"""Chromium geometry of main evidence, independent of analytical data."""

import plotly.graph_objects as go
import pytest
from playwright.sync_api import expect

import reserving_studio_dashboard as rsd
from reserving_studio_dashboard.examples.reference import create_demo_app
from test_dash_browser import browser, navigate

GEOMETRY = """({surface, fit, rows}) => {
    const main = document.querySelector('.da-main');
    const active = main.querySelector('.da-page:not([hidden])');
    const evidence = active?.querySelector(surface);
    if (!evidence) return false;
    const rect = evidence.getBoundingClientRect();
    const pageBottom = active.getBoundingClientRect().bottom;
    const usable = document.documentElement.clientHeight - parseFloat(getComputedStyle(main).paddingBottom);
    if (!(fit ? Math.abs(pageBottom + scrollY - usable) < 2 : pageBottom + scrollY > usable)) return false;
    if (surface === '.da-chart-frame') {
        const plot = evidence.querySelector('.js-plotly-plot');
        const l = plot?._fullLayout;
        return l && Math.abs(rect.height - l.height) < 1 && Math.abs(rect.width - l.width) < 1;
    }
    const scroll = rows === 'grid' ? evidence.querySelector('.ag-body-viewport') : evidence;
    return scroll && scroll.scrollHeight > scroll.clientHeight;
}"""


def wait_geometry(page, surface, *, fit=True, rows=""):
    page.wait_for_function(GEOMETRY, arg={"surface": surface, "fit": fit, "rows": rows}, timeout=15000)


def test_phone_navigation_does_not_stretch_when_switching_to_short_evidence():
    with browser(tables_app(), (393, 1050)) as (page, *_):
        sidebar = page.locator(".da-sidebar")
        main = page.locator(".da-main")
        nav = page.get_by_role("navigation", name="Dashboard pages")

        navigate(page, "Short grid")
        short_top = main.bounding_box()["y"]
        assert sidebar.bounding_box()["height"] - nav.bounding_box()["y"] - nav.bounding_box()["height"] <= 16
        navigate(page, "Long triangle")
        wait_geometry(page, ".da-table-scroll", rows="triangle")
        assert main.bounding_box()["y"] == pytest.approx(short_top, abs=1)

        toggle = page.get_by_role("button", name="Collapse navigation")
        toggle.click()
        expect(nav).to_be_hidden()
        assert main.bounding_box()["y"] < short_top
        page.get_by_role("button", name="Open navigation").click()
        expect(nav).to_be_visible()
        assert main.bounding_box()["y"] == pytest.approx(short_top, abs=1)

        page.set_viewport_size({"width": 1440, "height": 900})
        assert main.bounding_box()["y"] == sidebar.bounding_box()["y"] == 0
        assert main.bounding_box()["x"] == pytest.approx(sidebar.bounding_box()["width"], abs=1)


def test_single_chart_fills_space_at_mount_resize_and_return_without_expanding_mixed_view():
    with browser(create_demo_app()) as (page, *_):
        active = navigate(page, "Emergence Patterns")
        chart = active.locator(".da-chart-frame")
        plot = chart.locator(".js-plotly-plot")
        wait_geometry(page, ".da-chart-frame")
        assert plot.evaluate("el => el.layout.height == null")
        original = chart.bounding_box()["height"]
        page.set_viewport_size({"width": 1920, "height": 1370})
        wait_geometry(page, ".da-chart-frame")
        assert chart.bounding_box()["height"] == pytest.approx(original + 290, abs=1)

        mixed = navigate(page, "Actual vs Expected")
        expect(mixed.locator(".da-metrics")).to_be_visible()
        assert mixed.locator(".da-chart-frame").bounding_box()["height"] == pytest.approx(1040, abs=1)
        tracker = navigate(page, "Incurred Tracker")
        expect(tracker.locator(".da-navigator")).to_be_visible()
        assert tracker.locator(".da-chart-frame").bounding_box()["height"] == pytest.approx(1014, abs=1)

        navigate(page, "Emergence Patterns")
        wait_geometry(page, ".da-chart-frame")
        page.get_by_role("button", name="Collapse navigation").click()
        wait_geometry(page, ".da-chart-frame")
        page.get_by_role("button", name="Open navigation").click()
        page.set_viewport_size({"width": 390, "height": 844})
        wait_geometry(page, ".da-chart-frame", fit=False)
        chart_box = chart.bounding_box()
        controls = active.locator(".da-view-header").bounding_box()
        assert chart_box["height"] == pytest.approx(500, abs=1)
        assert chart_box["y"] >= controls["y"] + controls["height"]
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        mixed = navigate(page, "Actual vs Expected")
        assert mixed.get_attribute("data-viewport-fit") is None


def test_choice_can_requalify_a_view_between_single_and_mixed_evidence():
    figure = go.Figure(go.Scatter(x=[1, 2], y=[1, 2]))

    def provider(choices, _context):
        chart = rsd.PlotlyFigure("chart", "Observed values", figure)
        if choices["layout"] == "Mixed":
            return rsd.ViewResult([rsd.TextBlock("Notes", ("Context adds a second block.",)), chart])
        return rsd.ViewResult([chart])

    app = rsd.create_app(rsd.Dashboard("Evidence", "Synthetic", [
        rsd.Page("evidence", "Evidence", [rsd.View(
            "values", "Values", provider,
            [rsd.Choice("layout", "Layout", ("Chart", "Mixed"), "Chart", presentation="segmented")],
        )]),
    ]))
    with browser(app) as (page, *_):
        active = page.locator(".da-page:not([hidden])")
        frame = active.locator(".da-chart-frame")
        wait_geometry(page, ".da-chart-frame")
        assert frame.bounding_box()["height"] > 800
        page.get_by_text("Mixed", exact=True).click()
        expect(active.get_by_text("Context adds a second block.")).to_be_visible()
        page.wait_for_function(
            "() => document.querySelector('.da-page:not([hidden])').dataset.viewportFit === undefined"
        )
        assert frame.bounding_box()["height"] == pytest.approx(750, abs=1)
        assert frame.evaluate("el => el.style.getPropertyValue('--da-viewport-height') === ''")
        page.get_by_text("Chart", exact=True).click()
        expect(active.get_by_text("Context adds a second block.")).to_have_count(0)
        wait_geometry(page, ".da-chart-frame")
        assert frame.locator(".js-plotly-plot").evaluate(
            "el => el.layout.height == null && el.data[0].x.length === 2 && el.data[0].x[1] === 2"
        )


def tables_app():
    def table(key, count, triangle):
        table = rsd.DataTable(key, key, (rsd.TableColumn("uwy", "UWY"), rsd.TableColumn("12", "12 months", "number")),
                              [{"uwy": str(1900 + i), "12": float(i)} for i in range(count)])
        return rsd.triangle(table) if triangle else table

    return rsd.create_app(rsd.Dashboard("Table sizes", "Synthetic", [
        rsd.Page("short-triangle", "Short triangle", [table("short-triangle", 3, True)]),
        rsd.Page("long-triangle", "Long triangle", [table("long-triangle", 60, True)], description="An observed triangle with many cohorts."),
        rsd.Page("short-grid", "Short grid", [table("short-grid", 3, False)]),
        rsd.Page("long-grid", "Long grid", [table("long-grid", 60, False)]),
    ]))


@pytest.mark.parametrize("kind,surface,header,max_short", [
    ("triangle", ".da-table-scroll", "thead th", 160),
    ("grid", ".da-record-table", ".ag-header", 170),
])
def test_primary_tables_size_to_rows_or_viewport_with_sticky_header(kind, surface, header, max_short):
    with browser(tables_app(), (1920, 1080)) as (page, *_):
        active = navigate(page, f"Short {kind}")
        short = active.locator("tbody tr" if kind == "triangle" else ".ag-center-cols-container .ag-row")
        expect(short).to_have_count(3)
        assert active.locator(surface).bounding_box()["height"] <= max_short
        active = navigate(page, f"Long {kind}")
        table = active.locator(surface)
        wait_geometry(page, surface, rows=kind)
        height = table.bounding_box()["height"]
        assert height > 800

        page.set_viewport_size({"width": 600, "height": 620})
        wait_geometry(page, surface, rows=kind)
        assert table.bounding_box()["height"] < height - 460
        head = table.locator(header).first
        before_scroll = head.bounding_box()["y"]
        scroll = table.locator(".ag-body-viewport") if kind == "grid" else table
        scroll.evaluate("el => { el.scrollTop = 300; }")
        page.wait_for_function("e => e.scrollTop >= 290", arg=scroll.element_handle())
        assert head.bounding_box()["y"] == pytest.approx(before_scroll, abs=1)
        active = navigate(page, f"Short {kind}")
        expect(active.locator(surface).locator(header).first).to_be_visible()
        assert active.locator(surface).bounding_box()["height"] <= max_short
