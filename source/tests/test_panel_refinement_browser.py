"""Exact cleanup candidate: left-edge shell, chart-first pages, offline state."""

import json
from pathlib import Path

import pytest
from dashboard.blocks import TrackerPanel
from panel_dashboard.parity import build_parity_definition
from test_panel_parity_browser import (
    artifact as artifact,  # noqa: PLC0414 -- pytest fixture re-export
)
from test_panel_parity_browser import (
    assert_tracker,
    navigate,
    open_page,
)
from test_panel_prototype_browser import browser_page

EVIDENCE = Path(__file__).parents[2] / "build/review/panel-refinement"


@pytest.mark.parametrize("width,height", [(1920, 1080), (600, 900), (3840, 2160)])
def test_clean_shell_left_edge_and_same_page_state_offline(artifact, width, height):
    definition = build_parity_definition()
    incurred = definition.tabs[6].blocks[0]
    premium = definition.tabs[7].blocks[0]
    assert isinstance(incurred, TrackerPanel) and isinstance(premium, TrackerPanel)
    observations = {"viewport": [width, height], "screenshots": []}
    with browser_page(viewport={"width": width, "height": height}) as (
        page,
        errors,
        remote,
    ):
        open_page(page, artifact)
        toggle = page.get_by_role("button", name="Navigation", exact=True)
        edge = page.locator(".pd-sidebar-edge")
        assert edge.locator(".pd-nav-toggle button").count() == 1
        bounds = toggle.bounding_box()
        assert bounds["x"] < 52 and bounds["y"] < 52
        assert bounds["width"] >= 44 and bounds["height"] >= 44
        assert page.get_by_text("Reserving Overview", exact=True).count() == 0
        assert page.get_by_text("reserving-studio", exact=True).count() == 1
        assert page.get_by_text("Synthetic Motor Portfolio", exact=True).first.is_visible()

        def screenshot(label):
            path = EVIDENCE / f"{label}-{width}.png"
            page.screenshot(path=str(path), full_page=True)
            observations["screenshots"].append(str(path))

        for label, block, values in [
            ("Incurred Tracker", incurred, ("2023", "95%", "EUR Absolute")),
            ("Premium Tracker", premium, ("2024", "GEP", "EUR Absolute")),
        ]:
            navigate(page, label)
            controls = page.locator(f".pd-scope-{block.id} select")
            for index, value in enumerate(values):
                controls.nth(index).select_option(value)
            assert_tracker(page, block, values)
            assert not page.locator(".pd-note p").filter(visible=True).count()
            screenshot("incurred" if block.id == incurred.id else "premium")

        navigate(page, "Triangle Analysis")
        page.wait_for_function("""() => {
            const plots=deep(document,'.js-plotly-plot').filter(p=>p.clientWidth>0);
            const main=deep(document,'.pd-pages')[0].getBoundingClientRect();
            return plots.length===1 && plots[0].data?.[0]?.type==='heatmap'
                && plots[0].clientWidth>=main.width-96;
        }""")
        observations["heatmap"] = page.evaluate("""() => {
            const plot=deep(document,'.js-plotly-plot').find(p=>p.clientWidth>0);
            return {bounds:plot.getBoundingClientRect().toJSON(),ratios:plot.data[0].z};
        }""")
        assert page.get_by_text("Emergence Preview", exact=True).count() == 0
        assert not page.locator(".pd-note p").filter(visible=True).count()
        screenshot("triangle-analysis")

        toggle.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        assert toggle.evaluate("b=>getComputedStyle(b).outlineStyle") != "none"
        page.keyboard.press("Space")
        page.locator(".pd-app-sidebar").wait_for(state="hidden")
        assert toggle.is_visible() and edge.is_visible()
        page.wait_for_function("""() => {
            const edge=deep(document,'.pd-sidebar-edge')[0].getBoundingClientRect();
            return innerWidth<=820 ? edge.height<=48 : edge.width<=52;
        }""")
        observations["collapsedEdge"] = edge.bounding_box()
        screenshot("collapsed")
        # Collapse and reopen on the same loaded page across the compact boundary.
        page.set_viewport_size(
            {"width": 600 if width > 820 else 1920, "height": height}
        )
        assert toggle.is_visible()
        toggle.focus()
        page.keyboard.press("Space")
        page.locator(".pd-app-sidebar").wait_for(state="visible")
        page.set_viewport_size({"width": width, "height": height})
        for label, block, values in [
            ("Incurred Tracker", incurred, ("2023", "95%", "EUR Absolute")),
            ("Premium Tracker", premium, ("2024", "GEP", "EUR Absolute")),
        ]:
            navigate(page, label)
            assert_tracker(page, block, values)
        navigate(page, "Emergence Patterns")
        page.wait_for_function("""() => deep(document,'.js-plotly-plot').some(p=>
            p.clientWidth>0 && p.data.length===6 && p.clientWidth/p.clientHeight<=3.4)""")
        screenshot("emergence")
        navigate(page, "Details")
        assert page.get_by_text("Interpretation & limits", exact=True).is_visible()
        assert page.get_by_text("Demo interval percentages", exact=False).is_visible()
        screenshot("details")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        assert not errors
        assert not remote
        observations.update({"pageErrors": errors, "remoteRequests": remote})
    (EVIDENCE / f"browser-{width}.json").write_text(json.dumps(observations, indent=2))
