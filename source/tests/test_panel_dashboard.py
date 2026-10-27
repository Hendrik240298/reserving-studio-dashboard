"""Behavioral contract for the bounded, synthetic Panel comparison."""

from importlib import import_module, util

import panel as pn
import plotly.graph_objects as go
import pytest
from dashboard.blocks import (
    DashboardTab,
    DataTable,
    Grid,
    KeyValueList,
    Metric,
    MetricGrid,
    PlotlyFigure,
    StaticDashboard,
    TableColumn,
    TextBlock,
)


def renderer():
    assert util.find_spec("panel_dashboard"), "Panel renderer package must exist"
    return import_module("panel_dashboard.renderer")


def test_recursive_core_blocks_preserve_content_and_unknown_values():
    module = renderer()
    definition = StaticDashboard(
        "Comparison",
        "Synthetic",
        [
            DashboardTab(
                "overview",
                "Overview",
                "Evidence",
                "Prepared snapshot",
                [
                    Grid(
                        [
                            Grid(
                                [
                                    MetricGrid(
                                        [
                                            Metric("Unknown", None, "amount"),
                                            Metric("Zero", 0, "amount"),
                                        ]
                                    ),
                                    TextBlock(
                                        "Note", ["<script>not executable</script>"]
                                    ),
                                ],
                                [50, 50],
                            ),
                            KeyValueList("Context", [("Currency", "EUR")]),
                            PlotlyFigure(
                                "curve", "Curve", go.Figure(go.Scatter(y=[1, None, 3]))
                            ),
                            DataTable(
                                "results",
                                "Results",
                                [TableColumn("value", "Value", "amount")],
                                [{"value": None}, {"value": 0}],
                            ),
                        ],
                        [25, 25, 25, 25],
                    )
                ],
            )
        ],
    )
    view = module.render_dashboard(definition)
    assert isinstance(view, pn.Column)
    assert view.select(pn.Tabs)[0].dynamic is False
    html = "\n".join(str(item.object) for item in view.select(pn.pane.HTML))
    assert "Unknown" in html and "—" in html and "0" in html
    assert "&lt;script&gt;" in html and "<script>not executable" not in html
    assert "EUR" in html and "Evidence" in html
    table = next(p.object for p in view.select(pn.pane.HTML) if "<table" in p.object)
    assert 'data-value=""' in table and ">—</td>" in table
    assert 'data-value="0"' in table and ">0</td>" in table
    assert list(view.select(pn.pane.Plotly)[0].object.data[0].y) == [1, None, 3]
    assert max(column.max_width or 0 for column in view.select(pn.Column)) <= 1600


def definition(*blocks, tab_id="overview"):
    return StaticDashboard(
        "Comparison",
        "Synthetic",
        [DashboardTab(tab_id, "Overview", "Evidence", "", list(blocks))],
    )


@pytest.mark.parametrize(
    "bad, message",
    [
        (definition(PlotlyFigure("bad id", "Bad", go.Figure())), "identifier"),
        (
            definition(
                PlotlyFigure("dup", "A", go.Figure()),
                Grid([PlotlyFigure("dup", "B", go.Figure())], [100]),
            ),
            "Duplicate",
        ),
        (definition(Grid([TextBlock("A", [])], [50, 50])), "weights"),
        (definition(Grid([TextBlock("A", [])], [-1])), "weights"),
        (definition(tab_id=""), "identifier"),
        (StaticDashboard("Empty", "Synthetic", []), "tab"),
        (definition(MetricGrid([Metric("Bad", 1, "mystery")])), "format"),
        (
            definition(
                DataTable(
                    "table",
                    "Bad",
                    [TableColumn("a", "Same"), TableColumn("b", "Same")],
                    [],
                )
            ),
            "column",
        ),
    ],
)
def test_invalid_definitions_rejected_before_render(bad, message):
    with pytest.raises(ValueError, match=message):
        renderer().render_dashboard(bad)


def test_tracker_renders_comparative_native_evidence_without_radio_overlays():
    from panel_dashboard.navigator import UWYNavigator

    view = renderer().render_dashboard(definition(tracker()))
    navigators = view.select(UWYNavigator)
    assert len(navigators) == 1, "Tracker needs the real comparative evidence component"
    assert not view.select(pn.widgets.RadioBoxGroup)
    assert navigators[0].value == "2025"
    assert navigators[0].evidence.count('class="uwy-year"') == 5


def test_unbound_control_bar_is_explicitly_unsupported():
    from dashboard.blocks import Control, ControlBar

    with pytest.raises(TypeError, match="ControlBar"):
        renderer().render_dashboard(
            definition(Grid([ControlBar([Control("View", ["A"], "A")])], [100]))
        )


def tracker():
    from examples.compare_static_dashboards import build_framework_clone, demo_data

    return build_framework_clone(demo_data()).tabs[6].blocks[0]


def test_tracker_selectors_update_prepared_plot_without_mutating_definition():
    block = tracker()
    view = renderer().render_dashboard(definition(block))
    selectors = {w.name: w for w in view.select(pn.widgets.Select)}
    plot = view.select(pn.pane.Plotly)[0]
    assert plot.object.data[3].opacity == 1
    assert plot.object.data[0].opacity < 1
    selectors["Underwriting Year"].value = "2022"
    plot = view.select(pn.pane.Plotly)[0]
    assert plot.object.data[0].opacity == 1
    assert plot.object.data[3].opacity < 1
    selectors["View"].value = "EUR Absolute"
    plot = view.select(pn.pane.Plotly)[0]
    assert plot.object.data[0].y[0] == 500_000
    assert plot.object.layout.yaxis.title.text == "Cumulative Incurred"
    selectors["Prediction Interval"].value = "95%"
    plot = view.select(pn.pane.Plotly)[0]
    assert plot.object.data[5].name == "95% prediction interval"
    from panel_dashboard.navigator import UWYNavigator

    navigator = view.select(UWYNavigator)[0]
    assert all(f'data-uwy="{row.uwy}"' in navigator.evidence for row in block.rows)
    assert navigator.value == "2025"
    root = view.get_root()
    model = navigator._models[root.id][0]
    assert model.data.js_property_callbacks.get("change:value"), (
        "Navigator must have an offline JS link"
    )
    assert block.figure_states[0].figure.data[0].opacity is None


@pytest.mark.parametrize(
    "change, message",
    [
        ({"default_figure_state": "missing"}, "default"),
        ({"figure_states": []}, "state"),
        ({"rows": []}, "UWY"),
        ({"figure_state_controls": ["missing"]}, "control"),
    ],
)
def test_invalid_tracker_states_are_rejected(change, message):
    from dataclasses import replace

    with pytest.raises(ValueError, match=message):
        renderer().render_dashboard(definition(replace(tracker(), **change)))


def test_triangle_selector_uses_precomputed_views_and_preserves_unknown():
    module = renderer()
    assert hasattr(module, "TriangleTable"), "A bounded triangle component is required"
    columns = [
        TableColumn("uwy", "UWY"),
        TableColumn("12", "12 months", "amount"),
        TableColumn("24", "24 months", "amount"),
    ]
    incremental = DataTable(
        "inc",
        "Incremental",
        columns,
        [{"uwy": "2025", "12": 100, "24": 30}, {"uwy": "2026", "12": 80, "24": None}],
    )
    cumulative = DataTable(
        "cum",
        "Cumulative",
        columns,
        [{"uwy": "2025", "12": 100, "24": 130}, {"uwy": "2026", "12": 80, "24": None}],
    )
    block = module.TriangleTable(
        "triangle", "Incurred triangle", incremental, cumulative
    )
    view = module.render_dashboard(definition(block))
    selector = view.select(pn.widgets.Select)[0]
    table = next(p for p in view.select(pn.pane.HTML) if "<table" in p.object)
    assert 'data-value="30"' in table.object and ">—</td>" in table.object
    selector.value = "Cumulative"
    updated = next(p for p in view.select(pn.pane.HTML) if "<table" in p.object)
    assert 'data-value="130"' in updated.object and ">—</td>" in updated.object
    from dataclasses import replace

    with pytest.raises(ValueError, match="triangle.*selected"):
        module.render_dashboard(definition(replace(block, selected="Broken")))


def test_demo_reconciles_triangle_tracker_and_metrics_to_shared_synthetic_snapshot():
    assert util.find_spec("panel_dashboard.demo"), "Synthetic Panel demo must exist"
    demo = import_module("panel_dashboard.demo")
    from dashboard.blocks import TrackerPanel
    from examples.compare_static_dashboards import demo_data

    data = demo_data()
    dashboard = demo.build_demo_definition()
    assert "synthetic" in dashboard.footer.lower()
    assert [tab.id for tab in dashboard.tabs] == ["tracker", "triangle", "details"]
    blocks = dashboard.tabs[0].blocks
    metrics = next(b for b in dashboard.tabs[2].blocks if isinstance(b, MetricGrid))
    assert [m.value for m in metrics.metrics] == [
        data.incurred,
        data.ultimate,
        data.ibnr,
        data.loss_ratio,
    ]
    track = next(b for b in blocks if isinstance(b, TrackerPanel))
    triangle = next(
        b for b in dashboard.tabs[1].blocks if isinstance(b, renderer().TriangleTable)
    )
    for source, inc, cum in zip(
        data.rows, triangle.incremental.rows, triangle.cumulative.rows
    ):
        values = [inc[str(month)] for month in [12, 24, 36, 48, 60]]
        assert sum(value for value in values if value is not None) == pytest.approx(
            source["incurred"]
        )
        assert [v for v in cum.values() if isinstance(v, (int, float))][
            -1
        ] == pytest.approx(source["incurred"])
        for state in track.figure_states:
            trace = state.figure.data[state.trace_indices[source["uwy"]]]
            expected = (
                source["incurred"]
                if "EUR Absolute" in state.key
                else source["incurred"] / source["ultimate"]
            )
            assert [v for v in trace.y if v is not None][-1] == pytest.approx(expected)
    assert triangle.cumulative.rows[-1]["24"] is None
    view = demo.build_demo()
    assert view.select(pn.Tabs)[0].dynamic is False


def test_demo_export_refuses_to_overwrite_existing_html(tmp_path):
    demo = import_module("panel_dashboard.demo")
    output = tmp_path / "keep.html"
    output.write_text("existing artifact")
    with pytest.raises(FileExistsError):
        demo.export_demo(output)
    assert output.read_text() == "existing artifact"


def test_semantic_table_keeps_numeric_sorting_and_formats_unknown():
    view = renderer().render_dashboard(
        definition(
            DataTable(
                "numeric",
                "Numeric sorting",
                [TableColumn("amount", "Amount", "amount")],
                [{"amount": 900}, {"amount": 10000}, {"amount": None}],
            )
        )
    )
    table = next(p.object for p in view.select(pn.pane.HTML) if "<table" in p.object)
    assert 'data-kind="amount"' in table
    assert 'data-value="900"' in table and ">900</td>" in table
    assert 'data-value="10000"' in table and ">10,000</td>" in table
    assert 'data-value=""' in table and ">—</td>" in table
    assert 'aria-sort="none"' in table and 'type="button"' in table
    assert "Number(x)-Number(y)" in renderer().TABLE_SORT


def test_native_slickgrid_is_not_required_to_initialize_the_demo():
    # Bokeh 3.9.2 SlickGrid throws 'Cannot find stylesheet' under file://.
    view = import_module("panel_dashboard.demo").build_demo()
    assert not view.select(pn.widgets.DataFrame), (
        "Use self-contained semantic HTML tables"
    )
    tables = [p.object for p in view.select(pn.pane.HTML) if "<table" in p.object]
    assert tables


def test_shared_styles_cover_native_navigation_controls_and_scrolling_tables():
    module = renderer()
    view = import_module("panel_dashboard.demo").build_demo()
    assert module.CSS in view.select(pn.Tabs)[0].stylesheets
    assert all(module.CSS in w.stylesheets for w in view.select(pn.widgets.Select))
    assert ".pd-table-scroll" in module.CSS and "overflow-x: auto" in module.CSS
    assert 'aria-sort="ascending"' in module.CSS
    assert ":focus-visible" in module.CSS
    assert all(p.height is None or p.height <= 560 for p in view.select(pn.pane.Plotly))


def test_embedding_includes_uwy_even_when_navigator_has_a_js_link():
    from bokeh.document import Document
    from panel.io.embed import embed_state
    from panel.models.state import State

    view = import_module("panel_dashboard.demo").build_demo()
    document = Document()
    root = view.get_root(document)
    state = embed_state(
        view, root, document, json=False, progress=False, max_states=1000
    )
    assert isinstance(state, State)
    assert len(state.values) == 4, (
        "UWY, PI, relative/absolute and triangle must all be embedded"
    )
    assert any(value == "2025" for value in state.values)


def test_grid_respects_equal_height_policy():
    module = renderer()
    stretched = module.render_dashboard(
        definition(Grid([TextBlock("A", []), TextBlock("B", [])], [50, 50]))
    )
    natural = module.render_dashboard(
        definition(
            Grid([TextBlock("A", []), TextBlock("B", [])], [50, 50], equal_height=False)
        )
    )
    assert (
        next(
            f for f in stretched.select(pn.FlexBox) if "pd-shell" not in f.css_classes
        ).align_items
        == "stretch"
    )
    assert (
        next(
            f for f in natural.select(pn.FlexBox) if "pd-shell" not in f.css_classes
        ).align_items
        == "flex-start"
    )


def test_pandas_unknowns_do_not_become_text_or_zero():
    import pandas as pd

    view = renderer().render_dashboard(
        definition(
            MetricGrid(
                [
                    Metric("Unavailable", pd.NA, "amount"),
                    Metric("Not observed", float("nan"), "percent"),
                ]
            )
        )
    )
    html = "".join(p.object for p in view.select(pn.pane.HTML))
    assert html.count("<strong>—</strong>") == 2


def test_number_format_preserves_fractional_values():
    view = renderer().render_dashboard(
        definition(MetricGrid([Metric("Link ratio", 1.25, "number")]))
    )
    html = "".join(p.object for p in view.select(pn.pane.HTML))
    assert "<strong>1.25</strong>" in html


@pytest.mark.parametrize(
    "scenario",
    [
        "bad-selection",
        "duplicate-options",
        "duplicate-states",
        "missing-trace",
        "bad-trace-index",
        "ambiguous-key",
        "selected-row-mismatch",
    ],
)
def test_tracker_rejects_ambiguous_or_incomplete_contract(scenario):
    from dataclasses import replace

    block = tracker()
    if scenario == "bad-selection":
        controls = [replace(block.controls[0], selected="2099"), *block.controls[1:]]
        block = replace(block, controls=controls)
    elif scenario == "duplicate-options":
        controls = [
            replace(block.controls[0], options=["2022", "2022"]),
            *block.controls[1:],
        ]
        block = replace(block, controls=controls)
    elif scenario == "duplicate-states":
        block = replace(
            block, figure_states=[*block.figure_states, block.figure_states[0]]
        )
    elif scenario in {"missing-trace", "bad-trace-index"}:
        mapping = dict(block.figure_states[0].trace_indices)
        if scenario == "missing-trace":
            mapping.pop("2022")
        else:
            mapping["2022"] = -1
        block = replace(
            block,
            figure_states=[
                replace(block.figure_states[0], trace_indices=mapping),
                *block.figure_states[1:],
            ],
        )
    elif scenario == "ambiguous-key":
        # Key punctuation must not be repaired into another identifier.
        controls = [
            block.controls[0],
            replace(block.controls[1], key="bad key"),
            block.controls[2],
        ]
        states = [
            replace(s, key=s.key.replace("alpha=", "bad key="))
            for s in block.figure_states
        ]
        block = replace(
            block,
            controls=controls,
            figure_state_controls=("bad key", "view"),
            figure_states=states,
            default_figure_state="bad key=66.7%|view=% Relative",
        )
    else:
        block = replace(
            block, rows=[replace(row, selected=False) for row in block.rows]
        )
    with pytest.raises(ValueError, match=block.id):
        renderer().render_dashboard(definition(block))


def test_triangle_requires_two_actual_tables_with_the_same_columns():
    module = renderer()
    from dataclasses import replace

    block = (
        import_module("panel_dashboard.demo").build_demo_definition().tabs[1].blocks[0]
    )
    invalid = replace(
        block,
        cumulative=DataTable("other", "Other", [TableColumn("other", "Other")], []),
    )
    with pytest.raises(ValueError, match="triangle.*columns"):
        module.render_dashboard(definition(invalid))


def test_tracker_keeps_one_native_plotly_model_when_states_change():
    from panel.models.plotly import PlotlyPlot

    view = renderer().render_dashboard(definition(tracker()))
    root = view.get_root()
    original_id = next(iter(root.select({"type": PlotlyPlot}))).id
    selector = next(w for w in view.select(pn.widgets.Select) if w.label == "View")
    selector.value = "EUR Absolute"
    assert next(iter(root.select({"type": PlotlyPlot}))).id == original_id


def test_demo_exports_real_inline_snapshot(tmp_path):
    output = import_module("panel_dashboard.demo").export_demo(tmp_path / "panel.html")
    html = output.read_text()
    assert output.exists() and output.stat().st_size > 1_000_000
    assert "Synthetic" in html
    assert "State" in html and "PlotlyPlot" in html
    # Each component has a complete local snapshot, with disjoint ownership.
    import json
    import re

    document = json.loads(
        re.search(
            r'<script type="application/json"[^>]*>\s*(.*?)</script>', html, re.DOTALL
        ).group(1)
    )

    def objects(value):
        if isinstance(value, dict) and value.get("type") == "map":
            value = dict(value.get("entries", []))
        if isinstance(value, dict):
            yield value
            for child in value.values():
                yield from objects(child)
        elif isinstance(value, list):
            for child in value:
                yield from objects(child)

    states = [
        o for o in objects(document) if o.get("name") == "panel.models.state.State"
    ]
    groups = [
        [o for o in objects(state) if "header" in o and "content" in o]
        for state in states
    ]
    assert sorted(len(group) for group in groups) == [2, 30]
    patches = next(group for group in groups if len(group) == 30)
    plot_id = next(
        o["id"] for o in objects(document) if o.get("name", "").endswith("PlotlyPlot")
    )
    assert all(
        any(
            event.get("model", {}).get("id") == plot_id and event.get("attr") == "data"
            for event in json.loads(patch["content"]).get("events", [])
        )
        for patch in patches
    )
    table_patches = next(group for group in groups if len(group) == 2)
    assert all(
        event.get("model", {}).get("id") != plot_id
        for patch in table_patches
        for event in json.loads(patch["content"]).get("events", [])
    )
    from html.parser import HTMLParser

    class ResourceParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.remote = []

        def handle_starttag(self, tag, attrs):
            for key, value in attrs:
                if (
                    key in {"src", "href"}
                    and value
                    and value.startswith(("https://", "http://", "//"))
                ):
                    self.remote.append((tag, key, value))

    parser = ResourceParser()
    parser.feed(html)
    assert not parser.remote
