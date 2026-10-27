"""Exact-artifact offline acceptance for the new ten-UWY workbench."""

import os
from itertools import product
from pathlib import Path

import pytest
from panel_dashboard.workbench import build_workbench_definition, export_workbench
from test_panel_parity_browser import HELPER, assert_tracker, navigate
from test_panel_prototype_browser import browser_page

EVIDENCE = Path(__file__).parents[2] / "build/review/panel-workbench"


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    supplied = os.environ.get("PANEL_WORKBENCH_ARTIFACT")
    return (
        Path(supplied).absolute()
        if supplied
        else export_workbench(tmp_path_factory.mktemp("workbench") / "calendar.html")
    )


def open_page(page, artifact):
    page.goto(artifact.as_uri())
    page.locator(".pd-app-sidebar").wait_for(state="visible")
    page.evaluate(HELPER)


def test_all_100_tracker_states_navigator_mixed_orders_exact_axes_gaps(artifact):
    definition = build_workbench_definition()
    trackers = [(t.label, t.blocks[0]) for t in definition.tabs[-2:]]
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        selected = {}
        total = 0
        for label, block in trackers:
            navigate(page, label)
            scope = page.locator(f".pd-scope-{block.id}")
            count = 0
            for values in product(*(c.options for c in block.controls)):
                for i, value in reversed(list(enumerate(values))):
                    scope.locator("select").nth(i).select_option(value)
                assert_tracker(page, block, values)
                actual = page.evaluate(
                    "css=>{const p=scopePlot(css);return {x:[...p.data[0].x],gaps:p.data.slice(0,10).map(t=>({n:t.y.filter(v=>v===null).length,connect:t.connectgaps})),title:p._fullLayout.xaxis.title.text}}",
                    f".pd-scope-{block.id}",
                )
                assert actual["x"] == list(range(3, 121, 3))
                assert [t["n"] for t in actual["gaps"]] == [
                    1,
                    5,
                    9,
                    13,
                    17,
                    21,
                    25,
                    29,
                    33,
                    37,
                ]
                assert all(t["connect"] is False for t in actual["gaps"])
                assert actual["title"] == "Development · months"
                count += 1
                selected[block.id] = values
            assert count == (60 if block.id == "incurred-tracker" else 40)
            total += count
            for year in block.controls[0].options:
                scope.locator(f'button.uwy-row[data-uwy="{year}"]').click()
                values = (year, *selected[block.id][1:])
                assert_tracker(page, block, values)
                selected[block.id] = values
        assert total == 100
        for tab in definition.tabs[:-2]:
            navigate(page, tab.label)
            assert page.get_by_role(
                "heading", name=tab.title, exact=True
            ).first.is_visible()
            for label, block in reversed(trackers):
                navigate(page, label)
                assert_tracker(page, block, selected[block.id])
        assert not errors
        assert not remote


def test_six_triangles_two_claim_sets_real_cells_masks_scale_chronology(artifact):
    definition = build_workbench_definition()
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        for index in (1, 5):
            tab = definition.tabs[index]
            block = tab.blocks[0]
            navigate(page, tab.label)
            scope = page.locator(f".pd-scope-{block.id}")
            count = 0
            for values in product(*(c.options for c in block.controls)):
                for i, value in enumerate(values):
                    scope.locator("select").nth(i).select_option(value)
                expected = block.tables[values]
                table = scope.get_by_role("table", name=expected.title, exact=True)
                table.wait_for(state="visible")
                cells = table.locator("tbody tr").evaluate_all(
                    "rows=>rows.map(r=>[...r.cells].map(c=>c.dataset.value ?? c.textContent))"
                )
                assert cells == [
                    [
                        str(r.get(c.key)) if r.get(c.key) is not None else ""
                        for c in expected.columns
                    ]
                    for r in expected.rows
                ]
                if index == 1:
                    assert table.locator("thead button").count() == 0
                    assert table.locator("tbody tr").count() == 10
                    assert cells[-1][4:] == [""] * 37
                    assert cells[0][-1] == ""
                    assert (
                        table.locator("tbody tr")
                        .first.locator("td")
                        .nth(0)
                        .inner_text()
                        == f"{expected.rows[0]['3'] / 1_000_000:,.2f}"
                    )
                else:
                    header = table.locator("thead th").nth(2)
                    header.get_by_role("button").click()
                    assert header.get_attribute("aria-sort") == "ascending"
                count += 1
            assert count == (6 if index == 1 else 2)
        assert not errors
        assert not remote


def test_static_heatmap_and_emergence_exact_card_scope_real_axes_and_history(artifact):
    definition = build_workbench_definition()
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        for index, title, trace_count in [
            (2, "Incurred link ratios", 1),
            (3, "Incurred emergence", 11),
        ]:
            navigate(page, definition.tabs[index].label)
            card = page.locator(".pd-card").filter(
                has=page.get_by_role("heading", name=title, exact=True)
            )
            assert card.count() == 1
            plot = card.locator(".js-plotly-plot")
            page.wait_for_function(
                "p=>p?._fullLayout && p.clientWidth>0", arg=plot.element_handle()
            )
            actual = plot.evaluate(
                "p=>({traces:p.data.map(t=>({x:[...t.x],y:[...t.y],z:t.z,connect:t.connectgaps})),x:p._fullLayout.xaxis.title.text,y:p._fullLayout.yaxis.title.text,size:p._fullLayout._size.w,bounds:p.getBoundingClientRect().toJSON()})"
            )
            expected = definition.tabs[index].blocks[0].figure
            assert len(actual["traces"]) == trace_count
            assert actual["x"] == expected.layout.xaxis.title.text
            assert actual["y"] == expected.layout.yaxis.title.text
            assert actual["bounds"]["width"] >= 1500
            for observed, trace in zip(actual["traces"], expected.data):
                assert observed["x"] == list(trace.x)
                assert observed["y"] == list(trace.y)
                if index == 2:
                    assert observed["z"] == [list(row) for row in trace.z]
                else:
                    assert observed["connect"] is False
            page.screenshot(
                path=str(
                    EVIDENCE / f"{'heatmap' if index == 2 else 'emergence'}-1920.png"
                ),
                full_page=True,
            )
        # Resize the same active tracker instance and preserve independently bound controls.
        navigate(page, "Premium Tracker")
        block = definition.tabs[-1].blocks[0]
        scope = page.locator(".pd-scope-premium-development-tracker")
        values = ("2024", "GEP", "EUR Absolute")
        for i, value in enumerate(values):
            scope.locator("select").nth(i).select_option(value)
        for width, height in [(600, 900), (3840, 2160), (1920, 1080)]:
            page.set_viewport_size({"width": width, "height": height})
            assert_tracker(page, block, values)
            page.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
        assert not remote


@pytest.mark.parametrize("width,height", [(1920, 1080), (600, 900), (3840, 2160)])
def test_responsive_alignment_sidebar_edge_keyboard_and_screenshots(
    artifact, width, height
):
    with browser_page(viewport={"width": width, "height": height}) as (
        page,
        errors,
        remote,
    ):
        open_page(page, artifact)
        toggle = page.get_by_role("button", name="Navigation", exact=True)
        sidebar = page.locator(".pd-app-sidebar")
        a, b = toggle.bounding_box(), sidebar.bounding_box()
        if width > 820:
            assert abs(a["x"] - b["x"]) < 45 and a["y"] < 52
        toggle.focus()
        page.keyboard.press("Enter")
        sidebar.wait_for(state="hidden")
        page.keyboard.press("Enter")
        sidebar.wait_for(state="visible")
        for tab in build_workbench_definition().tabs:
            navigate(page, tab.label)
            assert page.get_by_role(
                "heading", name=tab.title, exact=True
            ).first.is_visible()
            page.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
        navigate(page, "Triangle Data")
        scope = page.locator(".pd-scope-triangle-views")
        table = scope.get_by_role(
            "table", name="Incremental Incurred · EUR m", exact=True
        )
        table.wait_for(state="visible")
        scroll = table.evaluate(
            "t=>{let p=t.parentElement;while(p&&p.scrollWidth<=p.clientWidth)p=p.parentElement;return p?{width:p.clientWidth,scroll:p.scrollWidth,overflow:getComputedStyle(p).overflowX}:null}"
        )
        if width < 1000:
            assert (
                scroll
                and scroll["scroll"] > scroll["width"]
                and scroll["overflow"] in ("auto", "scroll")
            )
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(EVIDENCE / f"triangles-{width}.png"), full_page=True)
        navigate(page, "Incurred Tracker")
        page.wait_for_function("scopePlot('.pd-scope-incurred-tracker')?.clientWidth>0")
        plot = page.evaluate(
            "scopePlot('.pd-scope-incurred-tracker').getBoundingClientRect().toJSON()"
        )
        evidence_width = page.evaluate(
            "scopePlot('.pd-scope-incurred-tracker')._fullLayout._size.w"
        )
        assert evidence_width >= plot["width"] * 0.60
        assert plot["right"] <= width and plot["width"] > 250
        if width > 1000:
            assert plot["width"] / plot["height"] <= 3
        page.screenshot(path=str(EVIDENCE / f"tracker-{width}.png"), full_page=True)
        for _ in range(35):
            page.keyboard.press("Tab")
            assert page.evaluate(
                """()=>{let e=document.activeElement;while(e.shadowRoot?.activeElement)e=e.shadowRoot.activeElement;for(let n=e;n;n=n.parentElement||n.getRootNode().host){const s=getComputedStyle(n);if(s.display==='none'||s.visibility==='hidden'||s.opacity==='0')return false;}return true;}"""
            )
        assert not errors
        assert not remote
