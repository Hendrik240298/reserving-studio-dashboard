"""Final-result workspace behavior through actual mounted callbacks."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, choose, navigate
from test_dash_photo_workspace_browser import settled

EVIDENCE = Path.cwd() / "build/verification/analytical-polish/browser"


@pytest.mark.parametrize("width,height", [(600, 1080), (1920, 1080), (2560, 1440), (3840, 2160)])
def test_results_fill_workspace_and_absolute_trackers_omit_relative_overlays(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app
    from reserving_studio_dashboard.examples.sensitivity import calculate_sensitivity

    calls = []

    def calculate(assumptions):
        calls.append(dict(assumptions))
        return calculate_sensitivity(assumptions)

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with browser(create_demo_app(calculate=calculate), (width, height)) as (page, *_):
        section = navigate(page, "Reserving Results")
        grid = section.locator(".ag-root")
        expect(grid).to_be_visible()
        page.wait_for_function("""() => {
            const root=document.querySelector('.da-page:not([hidden]) .ag-root');
            const body=root?.querySelector('.ag-center-cols-container');
            const viewport=root?.querySelector('.ag-center-cols-viewport');
            return body && viewport && body.clientWidth >= viewport.clientWidth - 2;
        }""")
        geometry = grid.evaluate("""e => ({
            content:e.querySelector('.ag-center-cols-container').clientWidth,
            viewport:e.querySelector('.ag-center-cols-viewport').clientWidth
        })""")
        if width >= 1920:
            assert abs(geometry["content"] - geometry["viewport"]) <= 2
        expect(section.locator(".da-calculation")).to_have_count(0)
        header = grid.locator('.ag-header-cell[col-id="uwy"]')
        header.locator(".ag-header-cell-label").click()
        expect(header).to_have_attribute("aria-sort", "ascending")
        header.locator(".ag-header-cell-label").click()
        expect(header).to_have_attribute("aria-sort", "descending")
        expect(grid.locator('.ag-row[row-index="0"] .ag-cell[col-id="uwy"]')).to_have_text("2026")
        if width == 1920:
            header.locator(".ag-header-cell-filter-button").click(force=True)
            field = page.locator(".ag-filter-body-wrapper input").first
            field.fill("2021")
            expect(grid.locator(".ag-row")).to_have_count(1)
            expect(grid.locator('.ag-row .ag-cell[col-id="uwy"]')).to_have_text("2021")
            field.fill("")
            expect(grid.locator(".ag-row")).to_have_count(10)
            page.keyboard.press("Escape")
        page.screenshot(path=str(EVIDENCE / f"{width}-results.png"), full_page=True)

        for label in ("Incurred Tracker", "Premium Tracker"):
            section = navigate(page, label)
            choose(page, section.locator(".da-view"), "view", "EUR Absolute")
            page.wait_for_function("""() => {
                const p=document.querySelector('.da-page:not([hidden]) .js-plotly-plot');
                return p?.data?.length===10 && p._fullLayout?.yaxis?.tickformat===',.0f';
            }""")
            settled(page)
            traces = section.locator(".js-plotly-plot").evaluate("p=>p.data.map(t=>({name:t.name,fill:t.fill}))")
            assert all(re.fullmatch(r"20\d\d", t["name"]) and not t.get("fill") for t in traces)
            section.locator('.da-uwy-row[data-uwy="2017"]').click()
            expect(section.locator(".da-tracker-summary")).to_contain_text("UWY 2017")
            settled(page)
            page.screenshot(path=str(EVIDENCE / f"{width}-{label.lower().replace(' ', '-')}-absolute.png"), full_page=True)
            choose(page, section.locator(".da-view"), "view", "% Relative")
            page.wait_for_function("""() => {
                const p=document.querySelector('.da-page:not([hidden]) .js-plotly-plot');
                return p?.data?.length>10 && p._fullLayout?.yaxis?.tickformat==='.0%';
            }""")
            assert not re.search(r"synthetic|demo|baseline|prepared", section.inner_text(), re.I)
        assert calls == []
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
