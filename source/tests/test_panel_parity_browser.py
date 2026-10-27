"""Actual eight-tab HTML acceptance; set PANEL_PARITY_ARTIFACT for exact bytes."""

from __future__ import annotations

import os
from itertools import product
from pathlib import Path

import pytest
from panel_dashboard.parity import build_parity_definition, export_parity
from test_panel_prototype_browser import browser_page

HELPER = """() => {
 window.deep = function(root, selector) {
   const result = [...root.querySelectorAll(selector)];
   if (root.shadowRoot) result.push(...deep(root.shadowRoot,selector));
   for (const node of root.querySelectorAll('*'))
     if (node.shadowRoot) result.push(...deep(node.shadowRoot,selector));
   return result;
 };
 window.scopePlot = css => deep(deep(document, css)[0],'.js-plotly-plot')[0];
} """


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    supplied = os.environ.get("PANEL_PARITY_ARTIFACT")
    return (
        Path(supplied).absolute()
        if supplied
        else export_parity(tmp_path_factory.mktemp("parity-browser") / "dashboard.html")
    )


def open_page(page, artifact):
    page.goto(artifact.as_uri())
    page.locator(".pd-app-sidebar").wait_for(state="visible")
    page.evaluate(HELPER)


def navigate(page, label):
    page.locator(".pd-app-nav").get_by_role("button", name=label, exact=True).click()


def test_all_eight_destinations_and_real_variant_tables_offline(artifact):
    definition = build_parity_definition()
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        assert page.locator(".pd-app-nav button").count() == 8
        for tab in definition.tabs:
            navigate(page, tab.label)
            assert page.get_by_role(
                "heading", name=tab.title, exact=True
            ).first.is_visible()
        for tab_id, scope_id in [
            ("triangle-data", "triangle-views"),
            ("claims", "claims-views"),
        ]:
            tab = next(t for t in definition.tabs if t.id == tab_id)
            block = tab.blocks[0]
            navigate(page, tab.label)
            scope = page.locator(f".pd-scope-{scope_id}")
            for values in product(*(c.options for c in block.controls)):
                for index, value in enumerate(values):
                    scope.locator("select").nth(index).select_option(value)
                table = block.tables[values]
                locator = scope.locator(f'table[aria-label="{table.title}"]')
                locator.wait_for(state="visible")
                assert scope.get_by_role(
                    "heading", name=table.title, exact=True
                ).is_visible()
                assert not scope.locator(".pd-note p").filter(visible=True).count()
                cells = locator.locator("tbody tr").evaluate_all(
                    "rows=>rows.map(r=>[...r.cells].map(c=>c.dataset.value))"
                )
                expected = [
                    [
                        str(row.get(c.key)) if row.get(c.key) is not None else ""
                        for c in table.columns
                    ]
                    for row in table.rows
                ]
                assert cells == expected
                # Same numeric sort contract applies to every real table variant.
                numeric = next(
                    i for i, c in enumerate(table.columns) if c.value_format == "amount"
                )
                header = locator.locator("thead th").nth(numeric)
                header.get_by_role("button").click()
                assert header.get_attribute("aria-sort") == "ascending"
                actual = locator.locator("tbody tr").evaluate_all(
                    "(rows,i)=>rows.map(r=>r.cells[i].dataset.value)", numeric
                )
                known = [float(v) for v in actual if v != ""]
                assert known == sorted(known)
                header.get_by_role("button").click()
                assert header.get_attribute("aria-sort") == "descending"
                actual = locator.locator("tbody tr").evaluate_all(
                    "(rows,i)=>rows.map(r=>r.cells[i].dataset.value)", numeric
                )
                known = [float(v) for v in actual if v != ""]
                assert known == sorted(known, reverse=True)
        assert not errors
        assert not remote


def assert_tracker(page, block, values):
    css = f".pd-scope-{block.id}"
    chosen = dict(zip((c.key for c in block.controls), values))
    key = "|".join(f"{key}={chosen[key]}" for key in block.figure_state_controls)
    state = next(s for s in block.figure_states if s.key == key)
    index = state.trace_indices[chosen["uwy"]]
    page.wait_for_function(
        "args=>{const p=scopePlot(args.css);return p?.data?.[args.index]?.opacity===1 && p._fullLayout?.yaxis.tickformat===args.format && p.data[args.index].name==='UWY '+args.year;}",
        arg={
            "css": css,
            "index": index,
            "year": chosen["uwy"],
            "format": state.figure.layout.yaxis.tickformat,
        },
    )
    actual = page.evaluate(
        "css=>{const p=scopePlot(css);return {data:p.data.map(t=>({y:[...t.y],color:t.line.color,opacity:t.opacity,name:t.name})),axis:p._fullLayout.yaxis.title.text,format:p._fullLayout.yaxis.tickformat};}",
        css,
    )
    assert actual["axis"] == state.figure.layout.yaxis.title.text
    for source, trace in zip(actual["data"], state.figure.data):
        assert len(source["y"]) == len(trace.y)
        for value, expected in zip(source["y"], trace.y):
            assert (
                value is None if expected is None else value == pytest.approx(expected)
            )
    assert actual["data"][index]["color"] == "#16835b"
    row = page.locator(f'{css} button.uwy-row[aria-pressed="true"]')
    assert row.count() == 1 and row.get_attribute("data-uwy") == chosen["uwy"]


def test_every_local_tracker_state_and_mixed_navigation_preserves_axes(artifact):
    definition = build_parity_definition()
    trackers = [
        (tab.label, tab.blocks[0])
        for tab in definition.tabs
        if tab.id in ("tracker", "premium-tracker")
    ]
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        expected = {}
        for label, block in trackers:
            navigate(page, label)
            scope = page.locator(f".pd-scope-{block.id}")
            count = 0
            for values in product(*(c.options for c in block.controls)):
                for i, value in enumerate(values):
                    scope.locator("select").nth(i).select_option(value)
                assert_tracker(page, block, values)
                expected[block.id] = values
                count += 1
            assert count == (30 if block.id == "incurred-tracker" else 20)
            # All navigator row→Select mappings, not merely widget labels.
            for year in block.controls[0].options:
                scope.locator(f'button.uwy-row[data-uwy="{year}"]').click()
                values = (year, *expected[block.id][1:])
                assert_tracker(page, block, values)
                expected[block.id] = values
        for label in [
            "Triangle Data",
            "Claims Overview",
            "Details",
            "Triangle Analysis",
            "Reserving Results",
            "Emergence Patterns",
        ]:
            navigate(page, label)
            for tracker_label, block in trackers:
                navigate(page, tracker_label)
                assert_tracker(page, block, expected[block.id])
        assert not errors
        assert not remote


@pytest.mark.parametrize("width,height", [(1920, 1080), (2560, 1440), (3840, 2160)])
def test_full_parity_desktop_workspace_and_static_chart_proportions(
    artifact, width, height
):
    with browser_page(viewport={"width": width, "height": height}) as (
        page,
        errors,
        remote,
    ):
        open_page(page, artifact)
        for label, scope in [
            ("Incurred Tracker", "incurred-tracker"),
            ("Premium Tracker", "premium-development-tracker"),
        ]:
            navigate(page, label)
            page.wait_for_function(
                "css=>scopePlot(css)?.clientWidth>0", arg=f".pd-scope-{scope}"
            )
            bounds = page.evaluate(
                "css=>({main:deep(document,'.pd-pages')[0].getBoundingClientRect().toJSON(),plot:scopePlot(css).getBoundingClientRect().toJSON(),pageWidth:document.documentElement.scrollWidth})",
                f".pd-scope-{scope}",
            )
            assert bounds["main"]["right"] >= width - 48
            assert bounds["pageWidth"] <= width
            assert bounds["plot"]["width"] / bounds["plot"]["height"] <= 3
            assert bounds["plot"]["bottom"] <= height - 20
        navigate(page, "Emergence Patterns")
        page.wait_for_function(
            "deep(document,'.js-plotly-plot').some(p=>p.data?.[0]?.name==='UWY 2022' && p.clientWidth>0 && p.clientWidth/p.clientHeight<=3.4)"
        )
        # Scope-independent static chart must not become another 4K pancake.
        bounds = page.evaluate(
            "() => deep(document,'.js-plotly-plot').filter(p=>p.data.length===6 && p.data[5].name.includes('Illustrative')).sort((a,b)=>b.clientWidth-a.clientWidth)[0].getBoundingClientRect().toJSON()"
        )
        assert bounds["width"] / bounds["height"] <= 3.4
        assert not errors
        assert not remote


@pytest.mark.parametrize("width", [600, 760, 820, 821, 960, 1180, 1181])
def test_eight_destination_navigation_and_state_survive_actual_resizing(
    artifact, width
):
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        navigate(page, "Premium Tracker")
        controls = page.locator(".pd-scope-premium-development-tracker select")
        controls.nth(0).select_option("2024")
        controls.nth(1).select_option("GEP")
        controls.nth(2).select_option("EUR Absolute")
        page.set_viewport_size({"width": width, "height": 900})
        for tab in build_parity_definition().tabs:
            navigate(page, tab.label)
            assert page.get_by_role(
                "heading", name=tab.title, exact=True
            ).first.is_visible()
        navigate(page, "Premium Tracker")
        block = build_parity_definition().tabs[-1].blocks[0]
        assert_tracker(page, block, ("2024", "GEP", "EUR Absolute"))
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        page.set_viewport_size({"width": 1920, "height": 1080})
        page.get_by_role("button", name="Navigation", exact=True).click()
        assert not page.locator(".pd-app-sidebar").is_visible()
        page.get_by_role("button", name="Navigation", exact=True).click()
        assert_tracker(page, block, ("2024", "GEP", "EUR Absolute"))
        assert not errors
        assert not remote


def test_exact_parity_html_through_temporary_loopback_static_host(artifact):
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(QuietHandler, directory=str(artifact.parent))
    )
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/{artifact.name}"
        with browser_page(offline=False) as (page, errors, remote):
            page.goto(url)
            page.locator(".pd-app-sidebar").wait_for(state="visible")
            page.evaluate(HELPER)
            navigate(page, "Premium Tracker")
            controls = page.locator(".pd-scope-premium-development-tracker select")
            for i, value in enumerate(("2023", "GEP", "EUR Absolute")):
                controls.nth(i).select_option(value)
            assert_tracker(
                page,
                build_parity_definition().tabs[-1].blocks[0],
                ("2023", "GEP", "EUR Absolute"),
            )
            assert not errors
            assert all(
                request.startswith(f"http://127.0.0.1:{server.server_port}/")
                for request in remote
            )
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)


def test_complete_active_keyboard_cycle_never_enters_invisible_pages(artifact):
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        for label in ("Premium Tracker", "Triangle Data", "Reserving Results"):
            navigate(page, label)
            page.locator(".pd-app-nav").get_by_role(
                "button", name="Incurred Tracker", exact=True
            ).focus()
            for _ in range(45):
                page.keyboard.press("Tab")
                focus = page.evaluate("""() => {let element=document.activeElement;
                    while(element.shadowRoot?.activeElement) element=element.shadowRoot.activeElement;
                    const hidden=[];
                    for(let node=element;node;node=node.parentElement||node.getRootNode().host){
                        const style=getComputedStyle(node);
                        if(style.opacity==='0'||style.visibility==='hidden'||style.display==='none') hidden.push(node.className);
                    }
                    return {tag:element.tagName,text:element.textContent,hidden};} """)
                assert not focus["hidden"], focus
        assert not errors
        assert not remote


@pytest.mark.parametrize("width", [1920, 900, 600])
def test_emergence_legend_is_contained_outside_the_evidence(artifact, width):
    with browser_page(viewport={"width": width, "height": 1080}) as (
        page,
        errors,
        remote,
    ):
        open_page(page, artifact)
        navigate(page, "Emergence Patterns")
        page.wait_for_function("""() => {const p=deep(document,'.js-plotly-plot').filter(p=>p.data.length===6 && p.data[5].name.includes('Illustrative'))[0];
          if(!p?._fullLayout) return false;
          const plot=p.getBoundingClientRect(),legend=p.querySelector('.legend')?.getBoundingClientRect(),size=p._fullLayout._size;
          return legend && legend.top>=plot.top+size.t+size.h && legend.right<=plot.right+1 && legend.bottom<=plot.bottom+1;} """)
        bounds = page.evaluate("""() => {const p=deep(document,'.js-plotly-plot').filter(p=>p.data.length===6 && p.data[5].name.includes('Illustrative'))[0];
          const plot=p.getBoundingClientRect();const legend=p.querySelector('.legend').getBoundingClientRect();const size=p._fullLayout._size;
          return {plot:plot.toJSON(),legend:legend.toJSON(),evidenceBottom:plot.top+size.t+size.h};} """)
        assert bounds["legend"]["top"] >= bounds["evidenceBottom"]
        assert bounds["legend"]["right"] <= bounds["plot"]["right"] + 1
        assert bounds["legend"]["bottom"] <= bounds["plot"]["bottom"] + 1
        assert not errors
        assert not remote
