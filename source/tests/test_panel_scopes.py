"""Independent native offline state boundaries, not a page-wide product."""

import json
from dataclasses import replace
from itertools import product

import panel as pn
import pytest
from bokeh.document import Document
from dashboard.blocks import DashboardTab, StaticDashboard
from panel_dashboard.demo import build_demo_definition
from panel_dashboard.offline import save_offline
from panel_dashboard.renderer import render_dashboard


def two_trackers():
    original = build_demo_definition().tabs[0].blocks[0]
    second = replace(original, id="second-tracker")
    return StaticDashboard(
        "Two components",
        "Synthetic",
        [
            DashboardTab("first", "First", "First", "", [original]),
            DashboardTab("second", "Second", "Second", "", [second]),
        ],
    )


def test_recursive_renderer_registers_disjoint_component_scopes():
    view = render_dashboard(two_trackers())
    scopes = getattr(view, "_pd_offline_scopes", ())
    assert len(scopes) == 2, (
        "Each analytical block needs its own native embedding boundary"
    )
    widgets = [set(scope.select(pn.widgets.Select)) for scope in scopes]
    assert all(len(group) == 3 for group in widgets)
    assert not widgets[0] & widgets[1]
    assert all(
        f"pd-scope-{scope._pd_analytical_scope}" in scope.css_classes
        for scope in scopes
    )
    root = view.get_root(Document())
    assert root is not None


def test_navigation_toggle_belongs_to_persistent_left_edge_not_main():
    view = render_dashboard(two_trackers())
    edge, main = view[0].objects
    toggle = view.select(pn.widgets.Toggle)[0]
    assert toggle in edge.select(pn.widgets.Toggle)
    assert toggle not in main.select(pn.widgets.Toggle)
    assert "pd-sidebar-edge" in edge.css_classes
    body = next(
        node for node in edge.select(pn.Column) if "pd-app-sidebar" in node.css_classes
    )
    assert toggle not in body.select(pn.widgets.Toggle)
    assert edge.visible and body.visible


def test_sidebar_identity_is_one_brand_and_segment_without_duplicate_caption():
    from panel_dashboard.parity import build_parity

    view = build_parity()
    identity = next(
        pane
        for pane in view.select(pn.pane.HTML)
        if "pd-app-identity" in pane.css_classes
    )
    assert "Reserving Overview" not in identity.object
    assert identity.object.count("reserving-studio") == 1
    assert "Synthetic Motor Portfolio" in identity.object


def state_models(document):
    if isinstance(document, dict):
        if document.get("name") == "panel.models.state.State":
            yield document
        for value in document.values():
            yield from state_models(value)
    elif isinstance(document, list):
        for value in document:
            yield from state_models(value)


def leaves(value):
    if isinstance(value, dict) and value.get("type") == "map":
        value = dict(value["entries"])
    if isinstance(value, dict):
        if "content" in value:
            yield value
        else:
            for child in value.values():
                yield from leaves(child)
    elif isinstance(value, list):
        for child in value:
            yield from leaves(child)


def test_scoped_export_records_local_leaves_not_global_product(tmp_path):
    from html.parser import HTMLParser

    class JSONParts(HTMLParser):
        def __init__(self):
            super().__init__()
            self.recording = False
            self.parts = []

        def handle_starttag(self, tag, attrs):
            if tag == "script" and dict(attrs).get("type") == "application/json":
                self.recording = True

        def handle_endtag(self, tag):
            if tag == "script":
                self.recording = False

        def handle_data(self, data):
            if self.recording:
                self.parts.append(data)

    output = save_offline(
        render_dashboard(two_trackers()), tmp_path / "scoped.html", max_states=30
    )
    parser = JSONParts()
    parser.feed(output.read_text())
    states = list(state_models(json.loads("".join(parser.parts))))
    assert len(states) == 2
    counts = [len(list(leaves(model["attributes"]["state"]))) for model in states]
    assert counts == [30, 30], (
        "Two 30-state components must not export 900 joint leaves"
    )


def test_scoped_budget_is_enforced_before_export(tmp_path):
    output = tmp_path / "too-many.html"
    with pytest.raises(ValueError, match="state budget"):
        save_offline(render_dashboard(two_trackers()), output, max_states=29)
    assert not output.exists()


def test_registered_view_rejects_unowned_analytical_controls(tmp_path):
    view = render_dashboard(two_trackers())
    view.append(pn.widgets.Select(options=["Unregistered", "Other"]))
    output = tmp_path / "unowned.html"
    with pytest.raises(ValueError, match="Unregistered analytical controls"):
        save_offline(view, output)
    assert not output.exists()


def test_tracker_export_does_not_override_explicit_sizing(tmp_path, caplog):
    save_offline(render_dashboard(two_trackers()), tmp_path / "sizing.html")
    assert "being overridden" not in caplog.text


def test_tracker_highlights_selected_curve_green_and_comparisons_gray():
    view = render_dashboard(two_trackers())
    figure = view.select(pn.pane.Plotly)[0].object
    assert figure.data[3].line.color == "#16835b"
    assert all(figure.data[i].line.color == "#526778" for i in (0, 1, 2, 4))


def test_tracker_adds_declared_known_values_beside_comparative_shapes():
    view = render_dashboard(two_trackers())
    html = "\n".join(str(pane.object) for pane in view.select(pn.pane.HTML))
    assert 'aria-label="Known emergence · %"' in html
    assert "Prepared comparative values" not in html


def test_empty_parity_descriptions_do_not_render_empty_prose_rows():
    from panel_dashboard.parity import build_parity

    html = "\n".join(str(pane.object) for pane in build_parity().select(pn.pane.HTML))
    assert "<p></p>" not in html


def test_custom_author_descriptions_are_still_rendered():
    from dashboard.blocks import DataTable, TableColumn

    original = build_demo_definition()
    tracker = replace(original.tabs[0].blocks[0], description="Author tracker context")
    table = DataTable(
        "custom-table",
        "Table",
        [TableColumn("uwy", "UWY")],
        [{"uwy": "2025"}],
        "Author table context",
    )
    custom = replace(
        original,
        tabs=[
            DashboardTab(
                "custom", "Custom", "Custom", "Author page context", [tracker, table]
            )
        ],
        footer="Author footer",
    )
    html = "\n".join(
        str(pane.object) for pane in render_dashboard(custom).select(pn.pane.HTML)
    )
    for description in (
        "Author tracker context",
        "Author table context",
        "Author page context",
        "Author footer",
    ):
        assert description in html


def test_two_scoped_trackers_keep_mixed_states_and_actual_axes_offline(tmp_path):
    from test_panel_prototype_browser import DEEP_HELPER, browser_page

    output = save_offline(
        render_dashboard(two_trackers()), tmp_path / "mixed.html", max_states=30
    )
    states = list(
        product(
            ["2022", "2023", "2024", "2025", "2026"],
            ["95%", "66.7%", "50%"],
            ["% Relative", "EUR Absolute"],
        )
    )
    with browser_page() as (page, errors, remote):
        page.goto(output.as_uri())
        page.evaluate(DEEP_HELPER)
        sidebar = page.locator(".pd-app-sidebar")

        def verify(component, label, state):
            sidebar.get_by_role("button", name=label, exact=True).click()
            page.wait_for_function(
                "args => { const node=qaDeep(document, args.css)[0]; const plot=node && qaDeep(node.shadowRoot||node,'.js-plotly-plot')[0]; return plot?.clientWidth > 0 && plot.data.filter(t=>t.opacity===1 && t.name.startsWith('UWY '))[0]?.name === 'UWY '+args.year && plot._fullLayout?.yaxis.tickformat === args.format; }",
                arg={
                    "css": f".pd-scope-{component}",
                    "year": state[0],
                    "format": ",.0f" if state[2] == "EUR Absolute" else ".0%",
                },
            )
            assert (
                page.locator(
                    f'.pd-scope-{component} button.uwy-row[aria-pressed="true"]'
                ).get_attribute("data-uwy")
                == state[0]
            )
            assert [
                page.locator(f".pd-scope-{component} select").nth(i).input_value()
                for i in range(3)
            ] == list(state)

        for index, a in enumerate(states):
            b = states[(index * 7 + 11) % len(states)]
            changes = [
                ("incurred-tracker", "First", a),
                ("second-tracker", "Second", b),
            ]
            if index % 2:
                changes.reverse()
            for component, label, state in changes:
                sidebar.get_by_role("button", name=label, exact=True).click()
                controls = page.locator(f".pd-scope-{component} select")
                for i, value in enumerate(state):
                    controls.nth(i).select_option(value)
                verify(component, label, state)
            verify("incurred-tracker", "First", a)
            verify("second-tracker", "Second", b)
        assert not errors
        assert not remote
