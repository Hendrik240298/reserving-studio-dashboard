"""Shared refinement contracts: no bespoke UI code in consumer pages."""

import json
from dataclasses import replace

import pytest

from reserving_studio_dashboard import (
    Calculation,
    Dashboard,
    NumberInput,
    Page,
    TextBlock,
    create_app,
)


def nodes(value):
    if isinstance(value, dict):
        if "props" in value:
            yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def test_calculation_can_belong_to_one_page_without_duplicating_controls():
    spec = Dashboard(
        "Portfolio",
        "Motor",
        (
            Page(
                "tracker",
                "Incurred Tracker",
                (TextBlock("Evidence", ("A",)),),
                description="Observed development",
            ),
            Page(
                "results",
                "Reserving Results",
                (),
                description="Selected method results",
            ),
        ),
        description="Synthetic reference · quarterly fixture",
    )
    calculation = Calculation(
        "sensitivity",
        "Assumptions",
        (NumberInput("factor", "Factor", 1.0, 0.8, 1.4),),
        lambda values: values,
        {"factor": 1.0},
        page_id="results",
        description="Synthetic ultimate sensitivity",
    )
    app = create_app(spec, calculation=calculation)
    response = app.server.test_client().get("/_dash-layout")
    assert response.status_code == 200
    layout = response.get_json()
    pages = [n for n in nodes(layout) if n["props"].get("className") == "da-page"]
    assert "da-calculate" not in json.dumps(pages[0])
    assert "da-calculate" in json.dumps(pages[1])
    assert sum(n["props"].get("id") == "da-calculate" for n in nodes(layout)) == 1
    assert "Synthetic ultimate sensitivity" in json.dumps(pages[1])
    with pytest.raises(ValueError, match="page"):
        create_app(spec, calculation=replace(calculation, page_id="absent"))


def test_custom_figure_policy_preserves_author_semantics_without_mutating_source():
    import plotly.graph_objects as go

    from reserving_studio_dashboard import PlotlyFigure
    from reserving_studio_dashboard.rendering import render_block

    source = go.Figure(
        go.Scatter(x=[0, 1], y=[0, None], line={"color": "#b91c1c", "dash": "dash"})
    )
    source.update_layout(
        title="Authored title",
        margin={"t": 68, "l": 42, "b": 76},
        legend={"orientation": "v", "x": 0.8},
        yaxis={"title": "Chosen denominator", "range": [0, 1.2], "tickformat": ".0%"},
    )
    before = source.to_json()
    block = PlotlyFigure("custom", "Custom evidence", source, style_policy="preserve")
    component = render_block(block)

    def components(item):
        yield item
        children = getattr(item, "children", None)
        for child in children if isinstance(children, (tuple, list)) else [children]:
            if hasattr(child, "to_plotly_json"):
                yield from components(child)

    graph = next(
        item for item in components(component) if type(item).__name__ == "Graph"
    )
    figure = graph.figure
    assert figure.layout.title.text == "Authored title"
    assert figure.layout.margin.t == 68
    assert figure.layout.legend.orientation == "v"
    assert figure.layout.yaxis.range == (0, 1.2)
    assert figure.data[0].line.color == "#b91c1c"
    assert source.to_json() == before
    with pytest.raises(ValueError, match="style"):
        render_block(replace(block, style_policy="unknown"))


def test_view_identifies_its_approved_result_revision_over_real_http():
    from reserving_studio_dashboard import View, ViewResult
    from test_dash_app import find_component
    from test_dash_review_regressions import render_view

    view = View(
        "evidence",
        "Evidence",
        lambda choices, context: ViewResult(
            (TextBlock("Value", (str(context["factor"]),)),)
        ),
    )
    spec = Dashboard("Example", "Segment", (Page("results", "Results", (view,)),))
    calculation = Calculation(
        "calc",
        "Calculate",
        (NumberInput("factor", "Factor", 1, 0.8, 1.4),),
        lambda values: values,
        {"factor": 1},
    )
    app = create_app(spec, calculation=calculation)
    client = app.server.test_client()
    store = find_component(client.get("/_dash-layout").get_json(), "dashboard-context")[
        "data"
    ]
    response = render_view(client, app, view, store)
    assert response.status_code == 200
    assert any(
        n["props"].get("data-result-revision") == "0"
        for n in nodes(response.get_json())
    )
    calculate = next(
        value["callback"].__wrapped__
        for key, value in app.callback_map.items()
        if "da-calculation-status" in key
    )
    new_store = calculate(1, 1.1, store)[0]
    response = render_view(client, app, view, new_store)
    assert response.status_code == 200
    assert any(
        n["props"].get("data-result-revision") == "1"
        for n in nodes(response.get_json())
    )


def test_standard_tracker_keeps_explicit_development_units():
    from reserving_studio_dashboard import (
        TrackerData,
        TrackerSeries,
        development_tracker,
    )

    data = TrackerData(
        (3, 6),
        (TrackerSeries("2026", (0, None), 0),),
        "Incurred · EUR",
        x_label="Development · months",
    )
    view = development_tracker(
        "tracker", "Development", lambda choices, context: data, years=("2026",)
    )
    result = view.provider({"uwy": "2026"}, {})
    assert result.blocks[0].figure.layout.xaxis.title.text == "Development · months"
