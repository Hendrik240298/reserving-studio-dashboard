"""Shared presentation regressions against the actual Dash DOM and callbacks."""

import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, navigate

EVIDENCE = Path.cwd() / "build/verification/polish-theme"
SIZES = [(600, 1080), (1920, 1080), (2560, 1440), (3840, 2160)]


def capture(page, name):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    page.wait_for_function("""() => [...document.querySelectorAll('.da-page:not([hidden]) .js-plotly-plot')]
        .every(p => p._fullLayout && Math.abs(p.clientWidth-p._fullLayout.width)<2
            && Math.abs(p.clientHeight-p._fullLayout.height)<2)""")
    page.screenshot(path=str(EVIDENCE / f"{name}.png"), full_page=True)


def styles(locator, *names):
    return locator.evaluate(
        "(e, ns) => Object.fromEntries(ns.map(n => [n,getComputedStyle(e)[n]]))",
        list(names),
    )


@pytest.mark.parametrize("width,height", SIZES)
def test_details_prose_card_fills_workspace_with_bounded_reading_lines(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, height)) as (page, *_):
        section = navigate(page, "Details")
        prose = section.locator(".da-prose")
        context = section.locator(".da-card").filter(has=page.locator("dl"))
        capture(page, f"{width}-details")
        a, b = prose.bounding_box(), context.bounding_box()
        assert abs(a["width"] - b["width"]) < 1, (a, b)
        assert abs(a["x"] - b["x"]) < 1, (a, b)
        assert prose.locator("p").first.bounding_box()["width"] <= 1100
        assert styles(prose, "borderRadius", "borderTopWidth") == {
            "borderRadius": "8px", "borderTopWidth": "1px"
        }
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")


def assert_segment_surface(group):
    geometry = group.evaluate("""e => {
        const b=e.getBoundingClientRect(),s=getComputedStyle(e);
        return {box:b.toJSON(),border:parseFloat(s.borderLeftWidth),
            labels:[...e.querySelectorAll('label')].map(l => ({box:l.getBoundingClientRect().toJSON(),
                margin:getComputedStyle(l).margin}))};
    }""")
    labels, box, border = geometry["labels"], geometry["box"], geometry["border"]
    assert all(label["margin"] == "0px" for label in labels), geometry
    assert abs(labels[0]["box"]["left"] - box["left"] - border) < 1, geometry
    assert abs(labels[-1]["box"]["right"] - box["right"] + border) < 1, geometry
    for previous, current in zip(labels[:-1], labels[1:], strict=True):
        assert abs(current["box"]["left"] - previous["box"]["right"]) < 1, geometry
    assert all(label["box"]["height"] >= 42 for label in labels), geometry
    selected = group.locator("label:has(input:checked)")
    assert styles(selected, "backgroundColor", "color") == {
        "backgroundColor": "rgb(48, 50, 53)", "color": "rgb(255, 255, 255)"
    }


@pytest.mark.parametrize("width,height", SIZES)
def test_segmented_options_have_contiguous_neutral_click_and_keyboard_states(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, height)) as (page, *_):
        destinations = page.locator(".da-nav-link").all_text_contents()
        coverage = {}
        for destination in destinations:
            section = navigate(page, destination)
            groups = section.locator(".da-segmented-input")
            coverage[destination] = groups.count()
            for index, group in enumerate(groups.all()):
                assert_segment_surface(group)
                options = group.locator("label")
                values = group.locator("input").evaluate_all("es=>es.map(e=>e.value)")
                for i, option in enumerate(options.all()):
                    option.hover()
                    hovered = styles(option, "color", "backgroundColor")
                    assert hovered["color"] in ("rgb(75, 75, 75)", "rgb(255, 255, 255)"), hovered
                    assert hovered["backgroundColor"] in (
                        "rgb(240, 240, 240)", "rgb(48, 50, 53)"
                    ), hovered
                    # Click at the option edge: the entire visible surface is interactive.
                    option.click(position={"x": 3, "y": 3})
                    expect(group.locator("input:checked")).to_have_value(values[i])
                    assert_segment_surface(group)
                radio = group.locator("input:checked")
                radio.focus()
                page.keyboard.press("ArrowRight")
                expect(group.locator("input:checked")).to_have_value(values[0])
                focused = group.locator("label:has(input:focus-visible)")
                assert styles(focused, "outlineWidth", "outlineColor") == {
                    "outlineWidth": "2px", "outlineColor": "rgb(22, 131, 91)"
                }
                page.keyboard.press("ArrowLeft")
                expect(group.locator("input:checked")).to_have_value(values[-1])
                assert_segment_surface(group)
                capture(page, f"{width}-{destination.lower().replace(' ', '-')}-segmented-{index}")
            capture(page, f"{width}-{destination.lower().replace(' ', '-')}")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        assert sum(coverage.values()) >= 5, coverage
        (EVIDENCE / f"{width}-segmented-coverage.json").write_text(json.dumps(coverage, indent=2))


@pytest.mark.parametrize("width,height", SIZES)
def test_tables_keep_rounded_outer_evidence_cards(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, height)) as (page, *_):
        for destination in ("Triangle Data", "Reserving Results"):
            section = navigate(page, destination)
            table = section.locator(".da-table-card")
            expect(table).to_be_visible()
            capture(page, f"{width}-{destination.lower().replace(' ', '-')}-table")
            assert styles(table, "borderRadius", "borderTopWidth", "backgroundColor", "padding") == {
                "borderRadius": "8px", "borderTopWidth": "1px",
                "backgroundColor": "rgb(255, 255, 255)", "padding": "12px"
            }
            assert abs(table.bounding_box()["width"] - section.bounding_box()["width"]) < 1
            if destination == "Triangle Data":
                scroll = section.locator(".da-table-scroll")
                if width == 600:
                    assert scroll.evaluate("e=>e.scrollWidth>e.clientWidth")
                    scroll.evaluate("e=>e.scrollLeft=500")
                    header = section.locator("thead th").first
                    assert abs(header.bounding_box()["x"] - scroll.bounding_box()["x"] - 1) < 1
            else:
                header = section.locator('.ag-header-cell[col-id="uwy"]')
                header.locator(".ag-header-cell-label").click()
                expect(header).to_have_attribute("aria-sort", "ascending")
                header.locator(".ag-header-cell-label").click()
                expect(header).to_have_attribute("aria-sort", "descending")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")


@pytest.mark.parametrize("width,height", SIZES)
def test_control_free_metric_results_are_compact_and_preserve_revision_metadata(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, height)) as (page, *_):
        section = navigate(page, "Actual vs Expected")
        expect(section.locator(".da-metric")).to_have_count(3)
        capture(page, f"{width}-actual-vs-expected-spacing")
        view, header, metrics, plot = [
            section.locator(s).bounding_box() for s in (
                ".da-view", ".da-view-header", ".da-metrics", ".da-plot-card"
            )
        ]
        geometry = dict(view=view, header=header, metrics=metrics, plot=plot)
        (EVIDENCE / f"{width}-actual-vs-expected-spacing.json").write_text(json.dumps(geometry, indent=2))
        assert header["height"] == 0, geometry
        assert abs(metrics["y"] - view["y"]) <= 1, geometry
        assert 8 <= plot["y"] - metrics["y"] - metrics["height"] <= 14, geometry
        expect(section.locator(".da-result")).to_have_attribute("data-result-revision", "0")
        expect(section.locator(".da-view-revision")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")


@pytest.mark.parametrize("width,height", SIZES)
def test_navigation_handle_centers_arrow_and_preserves_focus_target(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (width, height)) as (page, *_):
        toggle = page.locator(".da-sidebar-toggle")
        for collapsed in (False, True):
            expect(toggle).to_have_attribute("aria-expanded", "false" if collapsed else "true")
            assert styles(toggle, "display", "alignItems", "justifyContent", "padding", "lineHeight") == {
                "display": "flex", "alignItems": "center", "justifyContent": "center",
                "padding": "0px", "lineHeight": "18px"
            }
            geometry = toggle.evaluate("""e => {
                const r=document.createRange(); r.selectNodeContents(e);
                return {button:e.getBoundingClientRect().toJSON(),text:r.getBoundingClientRect().toJSON()};
            }""")
            button, text = geometry["button"], geometry["text"]
            assert button["width"] >= 44 and button["height"] >= 44
            for axis, dimension in (("x", "width"), ("y", "height")):
                assert abs(button[axis]+button[dimension]/2-text[axis]-text[dimension]/2) <= 1, geometry
            if width >= 1920:
                assert styles(toggle, "borderRadius")["borderRadius"] == "50%"
            toggle.focus()
            page.keyboard.press("Tab")
            page.keyboard.press("Shift+Tab")
            assert styles(toggle, "outlineWidth", "outlineColor") == {
                "outlineWidth": "2px", "outlineColor": "rgb(22, 131, 91)"
            }
            capture(page, f"{width}-navigation-{'collapsed' if collapsed else 'expanded'}")
            toggle.screenshot(path=str(EVIDENCE / f"{width}-handle-{'collapsed' if collapsed else 'expanded'}.png"))
            toggle.click()
        expect(toggle).to_have_attribute("aria-expanded", "true")
