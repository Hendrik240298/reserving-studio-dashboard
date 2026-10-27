"""Browser acceptance of the refined analytical workspace, not only CSS strings."""

from pathlib import Path

import pytest
from playwright.sync_api import expect
from test_dash_browser import browser, navigate

EVIDENCE = Path(__file__).parents[2] / "build/review/dash-refinement/browser"


def test_shared_tracker_has_comparative_headers_and_a_readable_desktop_workspace():
    from dash_examples.workbench import create_demo_app

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with browser(create_demo_app()) as (page, context, url, errors, remote):
        section = navigate(page, "Incurred Tracker")
        section.locator(".js-plotly-plot").wait_for()
        page.wait_for_function(
            '(()=>{const p=document.querySelector(".da-page:not([hidden]) .js-plotly-plot");return p && p._fullLayout && Math.abs(p._fullLayout.width-p.clientWidth)<=2 && Math.abs(p._fullLayout.height-p.clientHeight)<=2})()',
            timeout=5000,
        )
        before = EVIDENCE / "before-shared-tracker.png"
        if not before.exists():
            page.screenshot(path=str(before), full_page=True)
        expect(section.locator(".da-navigator-head")).to_contain_text("UWY")
        expect(section.locator(".da-navigator-head")).to_contain_text("Incurred")
        rows = section.locator(".da-uwy-row")
        expect(rows).to_have_count(10)
        assert all(not value for value in rows.locator("small").all_text_contents())
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.screenshot(path=str(EVIDENCE / "after-shared-tracker.png"), full_page=True)


def settled(page):
    page.wait_for_function(
        '(()=>{const p=document.querySelector(".da-page:not([hidden]) .js-plotly-plot");return p && p._fullLayout && Math.abs(p._fullLayout.width-p.clientWidth)<=2 && Math.abs(p._fullLayout.height-p.clientHeight)<=2})()',
        timeout=5000,
    )


@pytest.mark.parametrize(
    "width,height", [(600, 1080), (1920, 1080), (2560, 1440), (3840, 2160)]
)
def test_reference_pages_geometry_focus_resize_and_screenshots(width, height):
    from dash_examples.reference import create_demo_app

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with browser(create_demo_app(), (width, height)) as (
        page,
        context,
        url,
        errors,
        remote,
    ):
        expect(
            page.get_by_role("button", name="Calculate", exact=True)
        ).not_to_be_visible()
        for label in ("Incurred Tracker", "Emergence Patterns", "Reserving Results"):
            section = navigate(page, label)
            expect(section.locator(".da-result")).to_have_attribute(
                "data-result-revision", "0"
            )
            if label != "Reserving Results":
                settled(page)
                plot = section.locator(".js-plotly-plot")
                geometry = plot.evaluate(
                    '(p)=>{const b=p.getBoundingClientRect(),m=p.querySelector(".modebar").getBoundingClientRect();return {width:b.width,height:b.height,bottom:b.bottom,paperTop:b.top+p._fullLayout._size.t,modebarBottom:m.bottom}}'
                )
                assert geometry["height"] >= 440, geometry
                assert geometry["modebarBottom"] + 4 <= geometry["paperTop"], geometry
                if width >= 1920:
                    assert geometry["bottom"] <= height - 10, geometry
                if label == "Emergence Patterns":
                    legend = plot.locator(".legend").bounding_box()
                    axis = plot.locator(".xtitle").bounding_box()
                    assert legend["y"] >= axis["y"] + axis["height"] + 6, (legend, axis)
                for button in plot.locator(".modebar-btn").all():
                    button.focus()
                    page.keyboard.press("Tab")
                    page.keyboard.press("Shift+Tab")
                    assert button.evaluate(
                        '(e)=>e.matches(":focus-visible") && parseFloat(getComputedStyle(e).outlineWidth)>=2'
                    )
            else:
                expect(
                    section.get_by_role("button", name="Calculate", exact=True)
                ).to_be_visible()
                expect(section.locator(".ag-root")).to_be_visible()
                expect(section.locator(".da-metric")).to_have_count(0)
                table = section.locator(".ag-root").bounding_box()
                form = section.locator(".da-calculation").bounding_box()
                assert form["y"] >= table["y"] + table["height"]
                headers = section.locator(".ag-header-cell").evaluate_all(
                    "es=>es.map(e=>e.getBoundingClientRect().toJSON())"
                )
                assert (
                    max(h["y"] for h in headers) - min(h["y"] for h in headers) <= 1
                ), headers
                assert page.evaluate("document.documentElement.scrollHeight < 2400")
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth + 1"
            )
            page.screenshot(
                path=str(EVIDENCE / f"{width}-{label.lower().replace(' ', '-')}.png"),
                full_page=True,
            )
        navigate(page, "Incurred Tracker")
        page.get_by_role("button", name="Collapse navigation", exact=True).click()
        page.set_viewport_size({"width": max(600, width - 300), "height": height})
        settled(page)
        page.get_by_role("button", name="Open navigation", exact=True).click()
        settled(page)
        page.locator(".da-skip-link").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#da-main")).to_be_focused()
        expect(page.locator(".da-page:not([hidden]) h1")).to_have_text(
            "Incurred Tracker"
        )
        for _ in range(20):
            page.keyboard.press("Tab")
            assert not page.evaluate(
                '!!document.activeElement.closest(".da-page[hidden]")'
            )


def test_reference_calculation_propagates_approved_revision_and_retains_errors():
    from dash_examples.reference import create_demo_app
    from dash_examples.studio import calculate_sensitivity
    from test_dash_browser import choose

    calls = []

    def calculate(values):
        calls.append(dict(values))
        if values["ultimate_multiplier"] == 1.3:
            raise RuntimeError("PRIVATE calculation diagnostics")
        return calculate_sensitivity(values)

    with browser(create_demo_app(calculate=calculate)) as (
        page,
        context,
        url,
        errors,
        remote,
    ):
        section = navigate(page, "Incurred Tracker")
        settled(page)
        scope = section.locator(".da-view")
        choose(page, scope, "uwy", "2025")
        expect(scope.locator('.da-uwy-row[aria-pressed="true"]')).to_have_attribute(
            "data-uwy", "2025"
        )
        before = scope.locator(".js-plotly-plot").evaluate(
            '(p)=>Array.from(p.data.find(t=>t.name==="2025").y)'
        )
        section = navigate(page, "Reserving Results")
        metric = (
            page.locator(".da-metric")
            .filter(has=page.get_by_text("Selected ultimate · EUR", exact=True))
            .locator("strong")
        )
        initial = metric.inner_text()
        other = context.browser.new_context(viewport={"width": 1920, "height": 1080})
        try:
            second = other.new_page()
            second.goto(url)
            navigate(second, "Reserving Results")
            second_metric = (
                second.locator(".da-metric")
                .filter(has=second.get_by_text("Selected ultimate · EUR", exact=True))
                .locator("strong")
            )
            expect(second_metric).to_have_text(initial)
            field = page.get_by_label("Selected ultimate multiplier", exact=True)
            field.fill("1.1")
            field.press("Tab")
            expect(page.locator("#da-calculation-dirty")).to_contain_text(
                "Unapplied changes"
            )
            assert calls == []
            expect(metric).to_have_text(initial)
            page.get_by_role("button", name="Calculate", exact=True).click()
            expect(page.locator("#da-calculation-status")).to_have_text(
                "Calculation 1 applied."
            )
            expected = f"{sum(r['ultimate'] for r in calculate_sensitivity({'ultimate_multiplier': 1.1})['rows']):,.0f}"
            expect(metric).to_have_text(expected)
            expect(section.locator(".da-result")).to_have_attribute(
                "data-result-revision", "1"
            )
            expect(second_metric).to_have_text(initial)
            section = navigate(page, "Incurred Tracker")
            scope = section.locator(".da-view")
            expect(scope.locator(".da-result")).to_have_attribute(
                "data-result-revision", "1"
            )
            expect(scope.locator('.da-uwy-row[aria-pressed="true"]')).to_have_attribute(
                "data-uwy", "2025"
            )
            page.wait_for_function(
                '(expected)=>{const p=document.querySelector(".da-page:not([hidden]) .js-plotly-plot");return p && Array.from(p.data.find(t=>t.name==="2025").y).every((v,i)=>v==null ? expected[i]==null : Math.abs(v-expected[i])<1e-12)}',
                arg=[None if value is None else value / 1.1 for value in before],
            )
            choose(page, scope, "view", "EUR Absolute")
            page.wait_for_function(
                'document.querySelector(".da-page:not([hidden]) .js-plotly-plot")._fullLayout.yaxis.title.text.includes("EUR")'
            )
            section = navigate(page, "Emergence Patterns")
            expect(section.locator(".da-result")).to_have_attribute(
                "data-result-revision", "1"
            )
            section = navigate(page, "Reserving Results")
            field.fill("1.3")
            field.press("Tab")
            page.get_by_role("button", name="Calculate", exact=True).click()
            expect(page.locator("#da-calculation-error")).to_contain_text(
                "Previous results are unchanged"
            )
            assert "PRIVATE" not in page.locator("#da-calculation-error").inner_text()
            expect(metric).to_have_text(expected)
            expect(section.locator(".da-result")).to_have_attribute(
                "data-result-revision", "1"
            )
            field.fill("1.2")
            field.press("Tab")
            page.get_by_role("button", name="Calculate", exact=True).click()
            expect(page.locator("#da-calculation-status")).to_have_text(
                "Calculation 2 applied."
            )
            expect(section.locator(".da-result")).to_have_attribute(
                "data-result-revision", "2"
            )
            expect(page.locator("#da-calculation-error")).to_be_empty()
            assert calls == [
                {"ultimate_multiplier": 1.1},
                {"ultimate_multiplier": 1.3},
                {"ultimate_multiplier": 1.2},
            ]
        finally:
            other.close()


def test_results_grid_is_a_styled_table_not_stacked_unstyled_divs():
    from dash_examples.reference import create_demo_app

    with browser(create_demo_app()) as (page, context, url, errors, remote):
        section = navigate(page, "Reserving Results")
        expect(
            section.locator('.ag-row[row-index="0"] .ag-cell[col-id="uwy"]')
        ).to_have_text("2017")
        headers = section.locator(".ag-header-cell").evaluate_all(
            "es=>es.map(e=>e.getBoundingClientRect().toJSON())"
        )
        assert max(h["y"] for h in headers) - min(h["y"] for h in headers) <= 1, headers
        assert page.evaluate("document.documentElement.scrollHeight < 2400")
