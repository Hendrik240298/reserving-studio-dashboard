"""Bounded regressions for the three independent Panel review findings."""

import json

import panel as pn
import plotly.graph_objects as go
import pytest
from panel_dashboard.offline import inline_panel_resources, save_offline

DATA_IMAGE = "data:image/png;base64,iVBORw0KGgo="


def encoded(value):
    """Use Bokeh's native map representation, including nested layouts."""
    if isinstance(value, dict):
        return {"type": "map", "entries": [[k, encoded(v)] for k, v in value.items()]}
    if isinstance(value, list):
        return [encoded(v) for v in value]
    return value


def image_document(source, location):
    layout = {"images": [{"source": source}]}
    if location == "plain-model":
        payload = {
            "name": "panel.models.plotly.PlotlyPlot",
            "attributes": {"layout": layout},
        }
    elif location == "encoded-model":
        payload = {
            "name": "panel.models.plotly.PlotlyPlot",
            "attributes": {"layout": encoded(layout)},
        }
    else:
        patch = {
            "events": [
                {
                    "kind": "ModelChanged",
                    "model": {"id": "plot"},
                    "attr": "layout",
                    "new": encoded(layout),
                }
            ]
        }
        payload = {
            "name": "panel.models.state.State",
            "attributes": {
                "state": encoded(
                    {"alternate": {"header": "{}", "content": json.dumps(patch)}}
                )
            },
        }
    return '<script type="application/json">' + json.dumps(payload) + "</script>"


@pytest.mark.parametrize("location", ["plain-model", "encoded-model", "state-patch"])
@pytest.mark.parametrize(
    "source",
    [
        "https://example.org/image.png",
        "//example.org/image.png",
        "images/local.png",
        "/image.png",
        "#image",
    ],
)
def test_offline_rejects_plotly_image_resources(source, location):
    with pytest.raises(ValueError, match="External resource"):
        inline_panel_resources(image_document(source, location))


@pytest.mark.parametrize("location", ["plain-model", "encoded-model", "state-patch"])
def test_offline_allows_embedded_plotly_images(location):
    document = image_document(DATA_IMAGE, location)
    assert inline_panel_resources(document) == document


def test_offline_audits_real_native_alternate_plotly_layout(tmp_path):
    pn.extension("plotly")
    selector = pn.widgets.Select(options=["embedded", "external"], value="embedded")

    def figure(selected):
        return go.Figure(
            layout={
                "images": [
                    {
                        "source": DATA_IMAGE
                        if selected == "embedded"
                        else "https://example.org/alternate.png"
                    }
                ]
            }
        )

    view = pn.Column(selector, pn.panel(pn.bind(figure, selector)))
    output = tmp_path / "rejected.html"
    with pytest.raises(ValueError, match="External resource.*alternate.png"):
        save_offline(view, output)
    assert not output.exists()


def test_offline_rejects_remote_plotly_image_trace(tmp_path):
    pn.extension("plotly")
    figure = go.Figure(go.Image(source="https://example.org/image-trace.png"))
    output = tmp_path / "image-trace.html"
    with pytest.raises(ValueError, match="External resource.*image-trace.png"):
        save_offline(pn.Column(pn.pane.Plotly(figure)), output)
    assert not output.exists()


def definition(block):
    from dashboard.blocks import DashboardTab, StaticDashboard

    return StaticDashboard(
        "Review", "Synthetic", [DashboardTab("review", "Review", "Review", "", [block])]
    )


def tracker():
    from dashboard.blocks import Control, TrackerFigureState, TrackerPanel, TrackerRow

    figure = go.Figure(go.Scatter(y=[1]))
    return TrackerPanel(
        "review_tracker",
        "Tracker",
        [TrackerRow("2025", 0.5, 100, [0.5], selected=True)],
        [
            Control("UWY", ["2025"], "2025", "uwy"),
            Control("A", ["x"], "x", "a"),
            Control("B", ["y"], "y", "b"),
        ],
        ["a", "b"],
        [TrackerFigureState("a=x|b=y", figure, {"2025": 0})],
        "a=x|b=y",
    )


def test_tracker_rejects_colliding_generated_state_keys():
    from dataclasses import replace
    from itertools import product

    from dashboard.blocks import Control, TrackerFigureState
    from panel_dashboard.renderer import validate_dashboard

    block = tracker()
    options_a, options_b = ["x", "x|b=y"], ["y|b=z", "z"]
    generated = [f"a={a}|b={b}" for a, b in product(options_a, options_b)]
    assert len(generated) == 4 and len(set(generated)) == 3
    controls = [
        block.controls[0],
        Control("A", options_a, "x", "a"),
        Control("B", options_b, "y|b=z", "b"),
    ]
    states = [
        TrackerFigureState(key, block.figure_states[0].figure, {"2025": 0})
        for key in dict.fromkeys(generated)
    ]
    ambiguous = replace(
        block,
        controls=controls,
        figure_states=states,
        default_figure_state=generated[0],
    )
    with pytest.raises(ValueError, match="review_tracker.*collid"):
        validate_dashboard(definition(ambiguous))


@pytest.mark.parametrize("kind", ["amount", "number", "percent"])
@pytest.mark.parametrize(
    "value", [float("inf"), float("-inf"), "bad", "1.25", True, [1, 2], complex(1, 2)]
)
@pytest.mark.parametrize("component", ["metric", "table", "tracker"])
def test_invalid_numeric_values_fail_scoped_validation(value, kind, component):
    from dataclasses import replace

    from dashboard.blocks import DataTable, Metric, MetricGrid, TableColumn
    from panel_dashboard.renderer import validate_dashboard

    if component == "metric":
        block = MetricGrid([Metric("Reviewed amount", value, kind)])
        message = "MetricGrid.*Reviewed amount.*numeric"
    elif component == "table":
        block = DataTable(
            "review_table",
            "Table",
            [TableColumn("value", "Value", kind)],
            [{"value": value}],
        )
        message = "review_table.*value.*numeric"
    else:
        block = tracker()
        field = {
            "amount": "primary_value",
            "number": "development",
            "percent": "ratio",
        }[kind]
        row = replace(
            block.rows[0], **{field: [value] if field == "development" else value}
        )
        block = replace(block, rows=[row])
        message = "review_tracker.*2025.*numeric"
    with pytest.raises(ValueError, match=message):
        validate_dashboard(definition(block))


def test_secondary_tracker_development_is_validated():
    from dataclasses import replace

    from panel_dashboard.renderer import validate_dashboard

    block = tracker()
    block = replace(
        block, rows=[replace(block.rows[0], secondary_development=[float("inf")])]
    )
    with pytest.raises(
        ValueError, match="review_tracker.*secondary_development.*numeric"
    ):
        validate_dashboard(definition(block))


def test_invalid_metric_rejected_before_panel_initialization(monkeypatch):
    from dashboard.blocks import Metric, MetricGrid
    from panel_dashboard.renderer import render_dashboard

    monkeypatch.setattr(
        pn,
        "extension",
        lambda *a, **kw: pytest.fail("Views initialized before validation"),
    )
    with pytest.raises(ValueError, match="MetricGrid.*Bad.*numeric"):
        render_dashboard(definition(MetricGrid([Metric("Bad", "bad", "amount")])))


@pytest.mark.parametrize("component", ["metric", "table"])
def test_invalid_value_format_has_component_context(component):
    from dashboard.blocks import DataTable, Metric, MetricGrid, TableColumn
    from panel_dashboard.renderer import validate_dashboard

    if component == "metric":
        block = MetricGrid([Metric("Bad format", 1, "invalid")])
        message = "MetricGrid.*Bad format.*format"
    else:
        block = DataTable(
            "review_table", "Table", [TableColumn("value", "Value", "invalid")], []
        )
        message = "review_table.*value.*format"
    with pytest.raises(ValueError, match=message):
        validate_dashboard(definition(block))


def test_finite_missing_zero_fractional_values_keep_display_semantics():
    from decimal import Decimal

    import pandas as pd
    from dashboard.blocks import DataTable, Metric, MetricGrid, TableColumn
    from panel_dashboard.renderer import render_dashboard

    values = [None, pd.NA, float("nan"), Decimal("NaN"), 0, 1.25, Decimal("1.25")]
    for kind in ["amount", "number", "percent"]:
        blocks = [
            MetricGrid([Metric(f"Value {i}", v, kind) for i, v in enumerate(values)]),
            DataTable(
                "review_table",
                "Table",
                [TableColumn("value", "Value", kind)],
                [{"value": v} for v in values],
            ),
        ]
        from dashboard.blocks import Grid

        view = render_dashboard(definition(Grid(blocks, [50, 50])))
        html = "".join(p.object for p in view.select(pn.pane.HTML))
        assert html.count("<strong>—</strong>") == 4
        assert html.count(">—</td>") == 4
        expected_zero = "0.0%" if kind == "percent" else "0"
        assert f"<strong>{expected_zero}</strong>" in html
        expected_fraction = {"amount": "1", "number": "1.25", "percent": "125.0%"}[kind]
        assert html.count(f"<strong>{expected_fraction}</strong>") == 2
        assert html.count(f">{expected_fraction}</td>") == 2
