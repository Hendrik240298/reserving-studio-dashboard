"""Dashboard tab-by-tab review against rendered analytical evidence."""
from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, choose, navigate
from test_dash_polish_theme_browser import SIZES
from test_dash_refinement_browser import settled

EVIDENCE = Path.cwd() / "build/verification/dashboard-feedback"
FIRST_EVIDENCE = {
    "Details": ".da-card:has(dl)",
    "Triangle Data": ".da-view-header",
    "Triangle Analysis": ".da-view-header",
    "Emergence Patterns": ".da-view-header",
    "Reserving Results": ".da-view-header",
    "Actual vs Expected": ".da-metrics",
    "Incurred Tracker": ".da-view-header",
    "Premium Tracker": ".da-view-header",
    "Components": ".da-calculation",
}


def gap(before, after):
    a, b = before.bounding_box(), after.bounding_box()
    return b["y"] - a["y"] - a["height"]


@pytest.mark.parametrize("width,height", SIZES)
def test_reference_tab_spacing_and_calculation_placement(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with browser(create_demo_app(), (width, height)) as (page, *_, errors, remote):
        expect(page.locator(".da-nav-link")).to_have_text(list(FIRST_EVIDENCE))
        for name, selector in FIRST_EVIDENCE.items():
            section = navigate(page, name)
            first = section.locator(selector)
            expect(first).to_be_visible()
            assert 6 <= gap(section.locator(".da-page-description"), first) <= 15, name
            revision = section.locator(".da-result")
            if name != "Components":
                expect(revision).to_have_attribute("data-result-revision", "0")
            expect(section.get_by_text("Approved result", exact=False)).to_have_count(0)
            expect(section.locator(".da-calculation")).to_have_count(1 if name == "Components" else 0)
            if name == "Details":
                assert 6 <= gap(first, section.locator(".da-metrics")) <= 15
            if name in ("Triangle Data", "Triangle Analysis", "Emergence Patterns"):
                card = section.locator(".da-view-content > .da-card")
                expect(card).to_be_visible()
                assert 6 <= gap(first, card) <= 12, name
            if name in ("Emergence Patterns", "Actual vs Expected", "Incurred Tracker", "Premium Tracker"):
                settled(page)
            if name == "Components":
                expect(section.get_by_role("button", name="Calculate", exact=True)).to_be_visible()
                expect(section.locator(".da-grid .da-card")).to_have_count(2)
                expect(section.locator(".da-metric")).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            page.screenshot(path=str(EVIDENCE / f"{width}-{name.lower().replace(' ', '-')}.png"))
        assert not errors and not remote


def test_triangles_show_one_title_neutral_borders_and_working_variants():
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app()) as (page, *_):
        for name, variants in (
            ("Triangle Data", (("view", "Cumulative"), ("measure", "GWP"))),
            ("Triangle Analysis", (("measure", "GEP"),)),
        ):
            section = navigate(page, name)
            table = section.locator(".da-development-table")
            expect(table).to_be_visible()

            def check_triangle(table, section, name):
                title = table.get_attribute("aria-label")
                expect(section.get_by_text(title, exact=True).filter(visible=True)).to_have_count(1)
                assert "colour" not in section.inner_text().lower()
                assert "Adjacent cumulative" not in section.inner_text()
                cells = table.locator("td[data-value]:not(:first-child):not([data-value=''])")
                assert cells.count() > 0
                assert cells.evaluate_all("""cells => {
                    const ink = document.createElement('span');
                    ink.style.color = 'var(--da-table-ink)';
                    document.body.append(ink);
                    const expected = getComputedStyle(ink).color;
                    ink.remove();
                    return cells.slice(0, 80).every(e => {
                        const s = getComputedStyle(e);
                        return !e.style.backgroundColor && s.backgroundColor === 'rgb(255, 255, 255)'
                            && s.color === expected && ['borderRight','borderBottom'].every(
                            side => s[side+'Style']==='solid' && parseFloat(s[side+'Width']) >= 1
                                && s[side+'Color'] !== 'rgba(0, 0, 0, 0)');
                    });
                }""")
                expect(table.locator("td.da-future").first).to_be_empty()
                if name == "Triangle Data":
                    expect(section.get_by_role("heading", name=title)).to_contain_text("EUR m")

            check_triangle(table, section, name)
            for key, value in variants:
                prior = table.get_attribute("aria-label")
                choose(page, section.locator(".da-view"), key, value)
                expect(table).not_to_have_attribute("aria-label", prior)
                check_triangle(table, section, name)
