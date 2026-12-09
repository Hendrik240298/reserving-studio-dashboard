"""Shared shell and native controls for a compact analytical workspace."""

import json

import pytest

from reserving_studio_dashboard import (
    Choice,
    Dashboard,
    Page,
    View,
    ViewResult,
    create_app,
)
from test_dash_refinement import nodes


def test_segmented_choice_uses_native_radios_in_a_labelled_group():
    choice = Choice(
        "view", "View", ("Relative", "Absolute"), "Relative", presentation="segmented"
    )
    view = View("development", "Development", lambda c, s: ViewResult(), (choice,))
    spec = Dashboard(
        "Example", "Synthetic Motor Portfolio", (Page("tracker", "Tracker", (view,)),)
    )
    layout = create_app(spec).server.test_client().get("/_dash-layout").get_json()
    radios = [node for node in nodes(layout) if node.get("type") == "RadioItems"]
    assert len(radios) == 1
    assert radios[0]["props"]["value"] == "Relative"
    assert radios[0]["props"]["options"] == ["Relative", "Absolute"]
    assert radios[0]["props"]["id"]["key"] == "view"
    groups = [node for node in nodes(layout) if node.get("type") == "Fieldset"]
    assert len(groups) == 1
    assert groups[0]["props"]["children"][0]["type"] == "Legend"
    assert groups[0]["props"]["children"][0]["props"]["children"] == "View"
    assert "segmented" in json.dumps(groups[0])


@pytest.mark.parametrize("presentation", ["buttons", None, 1, ["select"]])
def test_unknown_control_presentation_is_rejected(presentation):
    choice = Choice("mode", "Mode", ("A", "B"), "A", presentation=presentation)
    view = View("evidence", "Evidence", lambda c, s: ViewResult(), (choice,))
    with pytest.raises(ValueError, match="presentation"):
        create_app(Dashboard("Test", "Synthetic", (Page("page", "Page", (view,)),)))


def test_sidebar_places_portfolio_before_navigation_and_keeps_footer_separate():
    spec = Dashboard(
        "Example",
        "Synthetic Motor Portfolio",
        (Page("tracker", "Tracker", ()),),
        valuation="2026 Q3",
        description="Analytical tools",
    )
    layout = create_app(spec).server.test_client().get("/_dash-layout").get_json()
    aside = next(node for node in nodes(layout) if node.get("type") == "Aside")
    children = aside["props"]["children"]
    assert children[1]["props"]["className"] == "da-sidebar-context"
    assert children[2]["props"]["id"] == "da-sidebar-nav"
    assert children[3]["props"]["className"] == "da-sidebar-footer"
    assert "Segment" in json.dumps(children[1])
    assert "Synthetic Motor Portfolio" in json.dumps(children[1])
    assert "Analytical tools" in json.dumps(children[3])
    assert not any(
        node["props"].get("className") == "da-segment" for node in nodes(layout)
    )


def test_segmented_choice_updates_evidence_with_click_and_keyboard():
    from playwright.sync_api import expect

    from reserving_studio_dashboard import TextBlock
    from test_dash_browser import browser, choose

    view = View(
        "development",
        "Development",
        lambda choices, context: ViewResult(
            (TextBlock("Selection", (choices["mode"] + " evidence",)),)
        ),
        (
            Choice(
                "mode",
                "Mode",
                ("Relative", "Absolute"),
                "Relative",
                presentation="segmented",
            ),
        ),
    )
    spec = Dashboard(
        "Example", "Synthetic Motor Portfolio", (Page("tracker", "Tracker", (view,)),)
    )
    with browser(create_app(spec)) as (page, context, url, errors, remote):
        page.set_default_timeout(3000)
        scope = page.locator(".da-view")
        expect(scope).to_contain_text("Relative evidence")
        choose(page, scope, "mode", "Absolute")
        expect(scope).to_contain_text("Absolute evidence")
        scope.get_by_role("radio", name="Absolute", exact=True).focus()
        page.keyboard.press("ArrowLeft")
        expect(scope.get_by_role("radio", name="Relative", exact=True)).to_be_checked()
        expect(scope).to_contain_text("Relative evidence")
