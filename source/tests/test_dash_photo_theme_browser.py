"""Photo-directed presentation contracts, measured in the real reference app.

Geometry and computed styles, not image pixel goldens, define acceptance.
Temporary browsers and loopback servers are owned by the shared context manager.
"""

import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, navigate

EVIDENCE = Path.cwd() / "build/verification/photo-theme"


def snapshot(page, name):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    page.wait_for_function(
        """() => Array.from(document.querySelectorAll('.da-page:not([hidden]) .da-chart-frame')).every(e => {
            const p=e.querySelector('.js-plotly-plot');
            return p?._fullLayout && Math.abs(p._fullLayout.width-p.clientWidth)<2 && Math.abs(p._fullLayout.height-p.clientHeight)<2;
        })"""
    )
    page.screenshot(path=str(EVIDENCE / f"{name}.png"), full_page=True)


def style(locator, *properties):
    return locator.evaluate(
        "(e, names) => Object.fromEntries(names.map(n => [n, getComputedStyle(e)[n]]))",
        list(properties),
    )


@pytest.mark.parametrize("width", [1920, 600])
def test_neutral_shell_typography_navigation_and_keyboard(width):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, 1080)) as (page, *_):
        section = navigate(page, "Incurred Tracker")
        expect(section.locator(".da-uwy-row")).to_have_count(10)
        snapshot(page, f"{width}-shell")
        tokens = page.locator(":root").evaluate(
            "e => {const s=getComputedStyle(e);return {ink:s.getPropertyValue('--da-ink').trim(),border:s.getPropertyValue('--da-border').trim(),canvas:s.backgroundColor,font:s.fontFamily}}"
        )
        assert tokens["canvas"] == "rgb(243, 244, 242)", tokens
        assert "Segoe UI" in tokens["font"] and "Inter" not in tokens["font"]
        assert style(section.locator("h1"), "fontSize")["fontSize"] == "22px"
        assert style(page.locator(".da-brand"), "fontFamily", "fontSize") == {
            "fontFamily": 'ui-monospace, "Cascadia Code", "Courier New", monospace',
            "fontSize": "20px",
        }
        active = page.locator(".da-nav-link.is-active")
        active_style = style(active, "color", "backgroundColor")
        assert active_style == {
            "color": "rgb(38, 38, 38)",
            "backgroundColor": "rgb(250, 250, 250)",
        }
        assert active.bounding_box()["height"] >= 44
        if width == 1920:
            sidebar = page.locator(".da-sidebar").bounding_box()
            assert sidebar["width"] == 264
            assert (
                style(page.locator(".da-main"), "paddingLeft")["paddingLeft"] == "30px"
            )
            toggle = page.locator(".da-sidebar-toggle").bounding_box()
            assert abs(toggle["x"] + toggle["width"] / 2 - sidebar["width"]) <= 1
            assert abs(toggle["y"] + toggle["height"] / 2 - 540) <= 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        toggle = page.locator(".da-sidebar-toggle")
        toggle.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        focus = style(toggle, "outlineWidth", "outlineColor")
        assert focus["outlineWidth"] == "2px"
        assert focus["outlineColor"] == "rgb(22, 131, 91)"
        toggle.click()
        expect(
            page.get_by_role("button", name="Open navigation", exact=True)
        ).to_be_visible()
        expect(page.locator(".da-brand")).to_be_hidden()
        page.get_by_role("button", name="Open navigation", exact=True).click()
        expect(page.locator(".da-brand")).to_be_visible()
        (EVIDENCE / f"{width}-shell-styles.json").write_text(
            json.dumps(tokens, indent=2)
        )


@pytest.mark.parametrize("width", [1920, 600])
def test_tracker_separate_surfaces_density_and_plot_clearance(width):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, 1080)) as (page, *_):
        section = navigate(page, "Incurred Tracker")
        plot = section.locator(".js-plotly-plot")
        plot.wait_for()
        page.wait_for_function(
            "() => {const p=document.querySelector('.da-page:not([hidden]) .js-plotly-plot');return p?._fullLayout && Math.abs(p._fullLayout.width-p.clientWidth)<2}"
        )
        snapshot(page, f"{width}-incurred-tracker")
        row = section.locator(".da-uwy-row").first
        assert row.bounding_box()["height"] == 74
        assert style(row.locator(".da-sparkline").first, "height")["height"] == "46px"
        chart_surface = section.locator(".da-tracker-plot")
        navigator = section.locator(".da-navigator")
        for surface in (chart_surface, navigator):
            assert style(surface, "borderTopWidth", "backgroundColor") == {
                "borderTopWidth": "1px",
                "backgroundColor": "rgb(255, 255, 255)",
            }
        assert (
            style(section.locator(".da-navigator-head"), "position")["position"]
            == "sticky"
        )
        chart_box, nav_box = chart_surface.bounding_box(), navigator.bounding_box()
        layout = section.locator(".da-tracker-layout").bounding_box()
        if width == 1920:
            assert 0.28 <= nav_box["width"] / layout["width"] <= 0.33
            assert nav_box["width"] >= 360
            assert abs(chart_box["y"] - nav_box["y"]) < 1
            assert abs(chart_box["height"] - nav_box["height"]) < 2
            assert nav_box["height"] >= 740
            assert 10 <= nav_box["x"] - chart_box["x"] - chart_box["width"] <= 18
        else:
            assert nav_box["y"] >= chart_box["y"] + chart_box["height"]
        geometry = plot.evaluate(
            "p => {const b=p.getBoundingClientRect(),m=p.querySelector('.modebar').getBoundingClientRect(),l=p.querySelector('.legend')?.getBoundingClientRect();return {width:p.clientWidth,figureWidth:p._fullLayout.width,height:p.clientHeight,figureHeight:p._fullLayout.height,modebarBottom:m.bottom,paperTop:b.top+p._fullLayout._size.t,legend:l?.toJSON()}}"
        )
        assert abs(geometry["width"] - geometry["figureWidth"]) < 2
        assert abs(geometry["height"] - geometry["figureHeight"]) < 2
        assert geometry["height"] >= 550
        if width == 1920:
            assert abs(geometry["height"] - chart_box["height"] + 26) < 2
        assert geometry["modebarBottom"] <= geometry["paperTop"]
        assert geometry["legend"] is not None
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        (EVIDENCE / f"{width}-tracker-geometry.json").write_text(
            json.dumps(
                {"chart": chart_box, "navigator": nav_box, "plot": geometry}, indent=2
            )
        )


@pytest.mark.parametrize("width", [1920, 600])
def test_inline_controlbar_segmented_choices_keyboard_and_wrap(width):
    from reserving_studio_dashboard import (
        Choice,
        Dashboard,
        Page,
        TableSurface,
        TextBlock,
        View,
        ViewResult,
        create_app,
    )
    from reserving_studio_dashboard.blocks import DataTable, TableColumn

    def provider(choices, context):
        return ViewResult(
            (
                TextBlock("Selected basis", (choices["basis"],)),
                TableSurface(
                    DataTable(
                        "corrections",
                        "Correction formatting",
                        (TableColumn("uwy", "UWY"), TableColumn("3", "3", "amount")),
                        ({"uwy": "2026", "3": -1200},),
                    ),
                    triangular=True,
                ),
            )
        )

    view = View(
        "controls",
        "Display controls",
        provider,
        controls=(
            Choice("year", "Underwriting Year", ("2026", "2025"), "2026"),
            Choice(
                "basis",
                "Ultimate Basis",
                ("Actuarial Ultimate", "Last QTR", "Planned Ultimate"),
                "Actuarial Ultimate",
                presentation="segmented",
            ),
            Choice(
                "view",
                "View",
                ("% Relative", "EUR Absolute"),
                "% Relative",
                presentation="segmented",
            ),
        ),
    )
    app = create_app(
        Dashboard(
            "Theme controls",
            "Synthetic Motor Portfolio",
            (Page("controls", "Controls", (view,)),),
            brand="reserving-studio",
        )
    )
    with browser(app, (width, 1080)) as (page, *_):
        section = navigate(page, "Controls")
        group = section.locator("fieldset").first
        selected = group.locator("label").filter(has=page.locator("input:checked"))
        snapshot(page, f"{width}-controls")
        assert style(selected, "backgroundColor", "color") == {
            "backgroundColor": "rgb(48, 50, 53)",
            "color": "rgb(255, 255, 255)",
        }
        assert style(group, "borderTopWidth", "paddingLeft", "marginLeft") == {
            "borderTopWidth": "0px",
            "paddingLeft": "0px",
            "marginLeft": "0px",
        }
        assert selected.bounding_box()["height"] >= 40
        if width == 1920:
            name = section.locator(".da-control > label").first.bounding_box()
            dropdown = section.locator(".dash-dropdown").first.bounding_box()
            assert (
                abs(
                    name["y"]
                    + name["height"] / 2
                    - dropdown["y"]
                    - dropdown["height"] / 2
                )
                < 2
            )
        radio = group.locator("input:checked")
        radio.focus()
        page.keyboard.press("ArrowRight")
        expect(group.locator("input:checked")).to_have_value("Last QTR")
        expect(section.get_by_text("Last QTR", exact=True).last).to_be_visible()
        focused_label = group.locator("label:has(input:focus-visible)")
        assert style(focused_label, "outlineWidth")["outlineWidth"] == "2px"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        negative = section.locator(".da-negative")
        expect(negative).to_have_text("(1,200)")
        assert style(negative, "color")["color"] == "rgb(38, 38, 38)"
        for control in section.locator(".da-control").all():
            box = control.bounding_box()
            assert box["x"] >= 0 and box["x"] + box["width"] <= width


@pytest.mark.parametrize("width", [1920, 600])
def test_compact_tables_kpis_and_area_scaled_navigator_badges(width):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, 1080)) as (page, *_):
        section = navigate(page, "Triangle Data")
        expect(section.locator("tbody tr")).to_have_count(10)
        snapshot(page, f"{width}-triangle-data")
        cell = section.locator("tbody tr").first
        assert 32 <= cell.bounding_box()["height"] <= 34
        header = section.locator("thead th").first
        assert style(header, "backgroundColor", "position") == {
            "backgroundColor": "rgb(240, 240, 240)",
            "position": "sticky",
        }
        latest = section.locator(".da-latest").first
        assert style(latest, "fontWeight", "textDecorationLine") == {
            "fontWeight": "700",
            "textDecorationLine": "underline",
        }

        scroll = section.locator(".da-table-scroll")
        if width == 600:
            assert scroll.evaluate("e => e.scrollWidth > e.clientWidth")
            scroll.evaluate("e => e.scrollLeft=400")
            assert scroll.evaluate("e => e.scrollLeft") > 0
            assert abs(header.bounding_box()["x"] - scroll.bounding_box()["x"] - 1) <= 1
        section = navigate(page, "Actual vs Expected")
        expect(section.locator(".da-metric")).to_have_count(3)
        snapshot(page, f"{width}-actual-vs-expected")
        assert (
            style(section.locator(".da-plot-card"), "borderTopWidth")["borderTopWidth"]
            == "1px"
        )
        assert (
            style(section.locator(".da-metric strong").first, "fontSize")["fontSize"]
            == "22px"
        )
        section = navigate(page, "Reserving Results")
        expect(section.locator(".ag-row").first).to_be_visible()
        snapshot(page, f"{width}-reserving-results")
        assert 32 <= section.locator(".ag-row").first.bounding_box()["height"] <= 34
        for label in ("Incurred Tracker", "Premium Tracker"):
            section = navigate(page, label)
            expect(section.locator(".da-amount-badge")).to_have_count(10)
            badges = section.locator(".da-amount-badge").evaluate_all(
                "es => es.map(e => {const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {width:r.width,height:r.height,radius:s.borderRadius,title:e.title}})"
            )
            assert all(
                43.9 <= b["width"] <= 58.1
                and abs(b["width"] - b["height"]) < 0.1
                and b["radius"] == "50%"
                and b["title"]
                for b in badges
            ), badges
            assert max(b["width"] for b in badges) - min(b["width"] for b in badges) > 5
            snapshot(page, f"{width}-{label.lower().replace(' ', '-')}")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
