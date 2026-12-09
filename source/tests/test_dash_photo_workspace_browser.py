"""Integrated analytical workspace: rendered evidence and actual interactions."""

from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, choose, navigate

EVIDENCE = (
    Path(__file__).parents[2] / "build/verification/analytical-polish/all-pages"
)


def test_selected_year_summary_has_visual_grouping_and_follows_navigation():
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app()) as (page, context, url, errors, remote):
        section = navigate(page, "Incurred Tracker")
        summary = section.locator(".da-tracker-summary")
        expect(summary).to_contain_text("UWY 2026")
        styles = summary.evaluate(
            "e=>{const s=getComputedStyle(e);return {display:s.display,gap:parseFloat(s.columnGap),padding:parseFloat(s.paddingLeft)}}"
        )
        assert styles["display"] == "flex"
        assert styles["gap"] >= 12
        assert styles["padding"] >= 12
        section.get_by_role("button", name="UWY 2017,", exact=False).click()
        expect(summary).to_contain_text("UWY 2017")
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(EVIDENCE / "selected-summary.png"), full_page=True)


def settled(page):
    page.wait_for_function(
        """() => [...document.querySelectorAll('.da-page:not([hidden]) .js-plotly-plot')].every(p => p._fullLayout && Math.abs(p._fullLayout.width-p.clientWidth)<2 && Math.abs(p._fullLayout.height-p.clientHeight)<2)"""
    )


@pytest.mark.parametrize(
    "width,height", [(600, 1080), (1920, 1080), (2560, 1440), (3840, 2160)]
)
def test_complete_reference_navigation_evidence_controls_and_resize(width, height):
    from reserving_studio_dashboard.examples.reference import (
        build_dashboard,
        create_demo_app,
    )
    from reserving_studio_dashboard.examples.sensitivity import calculate_sensitivity

    calls = []

    def calculate(assumptions):
        calls.append(dict(assumptions))
        return calculate_sensitivity(assumptions)

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with browser(create_demo_app(calculate=calculate), (width, height)) as (
        page,
        context,
        url,
        errors,
        remote,
    ):
        for destination in build_dashboard().pages:
            section = navigate(page, destination.label)
            expect(page.locator(".da-nav-link.is-active")).to_have_text(
                destination.label
            )
            for result in section.locator(".da-result").all():
                expect(result).to_have_attribute("data-result-revision", "0")
            expect(section.locator(".da-view-error:not(:empty)")).to_have_count(0)
            if destination.id == "triangle-data":
                expect(section.locator("tbody tr")).to_have_count(10)
                expect(section.locator(".da-latest")).to_have_count(10)
                expect(section.locator(".da-future").first).to_have_text("")
                expect(section).to_contain_text("EUR m")
            if destination.id in ("tracker", "premium-tracker"):
                expect(section.locator(".da-uwy-row")).to_have_count(10)
                expect(section.locator(".da-amount-badge")).to_have_count(10)
            if destination.id == "results":
                expect(section.locator(".ag-row").first).to_be_visible()
                expect(section.locator(".da-calculation")).to_have_count(0)
            elif destination.id == "components":
                expect(
                    section.get_by_role("button", name="Calculate", exact=True)
                ).to_be_visible()
            elif destination.id == "actual-vs-expected":
                expect(section.locator(".da-metric")).to_have_count(3)
                expect(
                    page.get_by_role("button", name="Calculate", exact=True)
                ).to_be_hidden()
            settled(page)
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth + 1"
            )
            for plot in section.locator(".js-plotly-plot").all():
                geometry = plot.evaluate(
                    """p=>{const r=p.getBoundingClientRect(), f=p._fullLayout, legend=p.querySelector('.legend')?.getBoundingClientRect(), title=p.querySelector('.xtitle')?.getBoundingClientRect(), toolbar=p.querySelector('.modebar')?.getBoundingClientRect(); return {paperTop:r.top+f._size.t,paperBottom:r.top+f._size.t+f._size.h,paperRight:r.left+f._size.l+f._size.w,toolbarBottom:toolbar?.bottom,legendRef:f.legend?.yref,legendTop:legend?.top,legendBottom:legend?.bottom,legendRight:legend?.right,titleBottom:title?.bottom}}"""
                )
                assert geometry["toolbarBottom"] <= geometry["paperTop"]
                if (
                    geometry["legendTop"] is not None
                    and geometry["titleBottom"] is not None
                ):
                    if geometry["legendRef"] == "paper":
                        assert geometry["legendTop"] >= geometry["paperTop"]
                        assert geometry["legendBottom"] <= geometry["paperBottom"] + 1
                        assert geometry["legendRight"] <= geometry["paperRight"] + 1
                    else:
                        assert geometry["legendTop"] >= geometry["titleBottom"]
            page.screenshot(
                path=str(EVIDENCE / f"{width}-{destination.id}.png"), full_page=True
            )

        section = navigate(page, "Triangle Data")
        scope = section.locator(".da-view")
        choose(page, scope, "measure", "GWP")
        choose(page, scope, "view", "Cumulative")
        expect(section.get_by_role("table", name="Cumulative GWP · EUR m")).to_be_visible()
        section = navigate(page, "Premium Tracker")
        scope = section.locator(".da-view")
        choose(page, scope, "measure", "GEP")
        choose(page, scope, "view", "EUR Absolute")
        page.wait_for_function(
            "() => document.querySelector('.da-page:not([hidden]) .js-plotly-plot')?._fullLayout?.yaxis?.title?.text?.includes('GEP')"
        )
        section.get_by_role("button", name="UWY 2024,", exact=False).click()
        expect(section.locator(".da-tracker-summary")).to_contain_text("UWY 2024")
        settled(page)
        assert calls == [], (
            "Navigation and display choices must not execute calculations"
        )

        # Reusing the mounted graph must follow real same-page physical resizing.
        alternate = (1920, 1080) if width == 600 else (900, 1080)
        page.set_viewport_size({"width": alternate[0], "height": alternate[1]})
        settled(page)
        page.set_viewport_size({"width": width, "height": height})
        settled(page)
        page.get_by_role("button", name="Collapse navigation", exact=True).click()
        settled(page)
        page.get_by_role("button", name="Open navigation", exact=True).click()
        settled(page)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
