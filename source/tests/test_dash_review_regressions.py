"""Focused regressions for independent review findings L1/L2/L3."""

import json

import plotly.graph_objects as go
import pytest
from dash._utils import stringify_id
from dash_dashboard import (
    Dashboard,
    DataTable,
    Page,
    PlotlyFigure,
    TableColumn,
    TableSurface,
    View,
    ViewResult,
)
from dash_dashboard.aio import ViewAIO
from dash_dashboard.app import create_app
from dash_dashboard.rendering import render_block
from plotly.utils import PlotlyJSONEncoder


def nodes(value):
    """Traverse serialized layout and callback response component trees."""
    if isinstance(value, dict):
        if "props" in value:
            yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def render_view(client, app, view, context):
    callback_id = next(key for key in app.callback_map if '"part":"body"' in key)
    callback = app.callback_map[callback_id]
    return client.post(
        "/_dash-update-component",
        json={
            "output": callback_id,
            "outputs": [
                {"id": ViewAIO.ids.body(view.id), "property": "children"},
                {"id": ViewAIO.ids.error(view.id), "property": "children"},
            ],
            "inputs": [
                {
                    **dependency,
                    "value": context if dependency["id"] == "dashboard-context" else [],
                }
                for dependency in callback["inputs"]
            ],
            "state": [
                {
                    **dependency,
                    "value": []
                    if '"control"' in dependency["id"]
                    else ViewAIO.ids.root(view.id),
                }
                for dependency in callback["state"]
            ],
            "changedPropIds": ["dashboard-context.data"],
        },
    )


@pytest.mark.parametrize(
    "kind,component_type", [("plot", "Graph"), ("table", "AgGrid")]
)
def test_evidence_ids_separate_shell_static_view_and_block_over_http(
    kind, component_type
):
    def evidence(identifier):
        if kind == "plot":
            return PlotlyFigure(
                identifier, "Evidence", go.Figure(go.Scatter(x=[1], y=[0]))
            )
        return DataTable(
            identifier,
            "Evidence",
            (TableColumn("value", "Value", "number"),),
            ({"value": 0},),
        )

    first = View(
        "foo",
        "First",
        lambda c, s: ViewResult((evidence("chart"), evidence("bar-chart"))),
    )
    second = View("foo-bar", "Second", lambda c, s: ViewResult((evidence("chart"),)))
    app = create_app(
        Dashboard(
            "Review",
            "Segment",
            (
                Page(
                    "evidence",
                    "Evidence",
                    (
                        evidence("main"),
                        evidence("foo-chart"),
                        evidence("foo-bar-chart"),
                        first,
                        second,
                    ),
                ),
            ),
        )
    )
    client = app.server.test_client()
    response = client.get("/_dash-layout")
    assert response.status_code == 200, response.text
    layout = response.get_json()
    context = next(
        n["props"]["data"]
        for n in nodes(layout)
        if n["props"].get("id") == "dashboard-context"
    )
    all_nodes = list(nodes(layout))
    for view in (first, second):
        response = render_view(client, app, view, context)
        assert response.status_code == 200, response.text
        payload = response.get_json()["response"]
        assert payload[stringify_id(ViewAIO.ids.error(view.id))]["children"] == ""
        all_nodes.extend(
            nodes(payload[stringify_id(ViewAIO.ids.body(view.id))]["children"])
        )
    identities = [n["props"]["id"] for n in all_nodes if "id" in n["props"]]
    assert len(identities) == len(set(map(stringify_id, identities)))
    evidence_nodes = [n for n in all_nodes if n.get("type") == component_type]
    expected = [
        {"component": "AnalyticalEvidence", "view": view, "kind": kind, "block": block}
        for view, block in (
            ("", "main"),
            ("", "foo-chart"),
            ("", "foo-bar-chart"),
            ("foo", "chart"),
            ("foo", "bar-chart"),
            ("foo-bar", "chart"),
        )
    ]
    assert [n["props"]["id"] for n in evidence_nodes] == expected
    if kind == "plot":
        revisions = [
            n["props"]["figure"]["layout"]["uirevision"] for n in evidence_nodes
        ]
        assert revisions == [
            json.dumps(identity, sort_keys=True, separators=(",", ":"))
            for identity in expected
        ]
        repeated = render_view(client, app, first, context).get_json()
        assert [
            n["props"]["figure"]["layout"]["uirevision"]
            for n in nodes(repeated)
            if n.get("type") == "Graph"
        ] == revisions[3:5]


@pytest.mark.parametrize("triangular", [False, True])
@pytest.mark.parametrize("show_title", [False, True])
def test_declared_amount_unit_survives_both_geometries_and_suppressed_title(
    triangular, show_title
):
    table = DataTable(
        "payments",
        "Payments",
        (TableColumn("uwy", "UWY"), TableColumn("3", "3", "amount")),
        ({"uwy": "2026", "3": 2_000_000},),
        description="Authored interpretation",
    )
    rendered = json.loads(
        json.dumps(
            render_block(
                TableSurface(table, triangular, 1_000_000, "EUR m"),
                show_title=show_title,
            ),
            cls=PlotlyJSONEncoder,
        )
    )
    rendered_nodes = list(nodes(rendered))
    assert any(n["props"].get("children") == "EUR m" for n in rendered_nodes)
    assert any(
        n["props"].get("children") == "Authored interpretation" for n in rendered_nodes
    )
    assert any(n["type"] == "H2" for n in rendered_nodes) is show_title
    if triangular:
        cell = next(
            n["props"]
            for n in rendered_nodes
            if n["props"].get("data-value") == "2000000"
        )
        assert cell["children"] == "2.00"
    else:
        grid = next(n["props"] for n in rendered_nodes if n["type"] == "AgGrid")
        assert grid["rowData"][0]["3"] == 2_000_000
        assert "/ 1000000" in grid["columnDefs"][1]["valueFormatter"]["function"]
    assert table.rows[0]["3"] == 2_000_000


@pytest.mark.parametrize("value", [1e308, -1e308])
def test_percent_formatter_rejects_final_display_overflow(value):
    from dash_dashboard.rendering import format_value

    with pytest.raises(ValueError, match="[Pp]ercent.*overflow"):
        format_value(value, "percent")
    assert format_value(0.1234, "percent") == "12.3%"
    assert format_value(0, "percent") == "0.0%"


@pytest.mark.parametrize("value", [1e308, -1e308])
@pytest.mark.parametrize("geometry", ["plain", "records", "triangle"])
def test_table_percent_overflow_rejected_at_shared_evidence_boundary(value, geometry):
    from dash_dashboard.model import validate_evidence

    table = DataTable(
        "ratios",
        "Ratios",
        (TableColumn("uwy", "UWY"), TableColumn("3", "3", "percent")),
        ({"uwy": "2026", "3": value},),
    )
    evidence = (
        table if geometry == "plain" else TableSurface(table, geometry == "triangle")
    )
    with pytest.raises(ValueError, match="numeric evidence"):
        validate_evidence(evidence)
    with pytest.raises(ValueError, match="numeric evidence"):
        render_block(evidence)


@pytest.mark.parametrize("triangular", [False, True])
@pytest.mark.parametrize(
    "kind,value,display", [("percent", 0.125, "12.5%"), ("number", 2, "2")]
)
def test_amount_scale_does_not_scale_percent_or_number_columns(
    triangular, kind, value, display
):
    import pandas as pd
    from dash_dashboard.model import validate_evidence

    table = DataTable(
        "values",
        "Values",
        (TableColumn("uwy", "UWY"), TableColumn("3", "3", kind)),
        tuple(
            {"uwy": str(2022 + i), "3": item}
            for i, item in enumerate((value, 0, None, pd.NA, float("nan")))
        ),
    )
    surface = TableSurface(table, triangular, amount_scale=1e-310)
    validate_evidence(surface)
    rendered = json.loads(json.dumps(render_block(surface), cls=PlotlyJSONEncoder))
    if triangular:
        cells = [
            n["props"]
            for n in nodes(rendered)
            if n["type"] == "Td" and n["props"].get("data-value") == str(value)
        ]
        assert cells[0]["children"] == display
        assert (
            sum(n["props"].get("className") == "da-future" for n in nodes(rendered))
            == 3
        )
    else:
        grid = next(n["props"] for n in nodes(rendered) if n["type"] == "AgGrid")
        assert [row["3"] for row in grid["rowData"]] == [value, 0, None, None, None]
        assert (
            "params.value / 1)" in grid["columnDefs"][1]["valueFormatter"]["function"]
        )
    assert table.rows[0]["3"] == value
