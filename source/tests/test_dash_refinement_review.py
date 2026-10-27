"""Regressions for independent review IC-01/IC-02, including real Dash HTTP."""

import math
from urllib.parse import unquote
from xml.etree import ElementTree

import pandas as pd
import plotly.graph_objects as go
import pytest
from dash._utils import stringify_id
from dash_dashboard import (
    Choice,
    Dashboard,
    Page,
    PlotlyFigure,
    TrackerData,
    TrackerSeries,
    View,
    ViewResult,
    create_app,
    development_tracker,
)
from dash_dashboard.aio import ViewAIO
from dash_dashboard.rendering import styled_figure
from test_dash_aio import post_render
from test_dash_app import find_component
from test_dash_refinement import nodes


def render_http(view):
    app = create_app(
        Dashboard("Review", "Segment", (Page("results", "Results", (view,)),))
    )
    client = app.server.test_client()
    layout = client.get("/_dash-layout")
    assert layout.status_code == 200
    context = find_component(layout.get_json(), "dashboard-context")["data"]
    response = post_render(app, view, values=("2026",), keys=("uwy",), context=context)
    assert response.status_code == 200
    payload = response.get_json()["response"]
    error = payload[stringify_id(ViewAIO.ids.error(view.id))]["children"]
    return payload, error


def mapped_view(source, policy, mapping):
    return View(
        "custom",
        "Custom",
        lambda choices, context: ViewResult(
            (PlotlyFigure("evidence", "Evidence", source, style_policy=policy),),
            trace_indices=mapping,
        ),
        (Choice("uwy", "UWY", ("2025", "2026"), "2026"),),
    )


@pytest.mark.parametrize("policy", ["preserve", "dashboard"])
def test_mapped_policy_survives_http_without_mutating_authored_figure(policy):
    source = go.Figure(
        [
            go.Scatter(
                x=[3, 6],
                y=[0, None],
                name=year,
                line={"color": color, "width": 6, "dash": "dash"},
                marker={"color": color, "size": 9},
                opacity=0.7,
            )
            for year, color in (("2025", "#b91c1c"), ("2026", "#7c3aed"))
        ]
    )
    source.update_layout(
        title="Authored title",
        width=910,
        height=610,
        xaxis={"title": "Age in months", "range": [0, 12]},
        yaxis={"title": "Chosen basis", "range": [0, 2], "tickformat": ".0%"},
        legend={"orientation": "v", "x": 0.8, "y": 0.9},
        margin={"t": 88, "b": 76, "l": 42, "r": 28},
    )
    before = source.to_json()
    payload, error = render_http(mapped_view(source, policy, {"2025": 0, "2026": 1}))
    assert error == ""
    rendered = next(
        n["props"]["figure"] for n in nodes(payload) if n.get("type") == "Graph"
    )
    assert source.to_json() == before
    assert rendered["layout"]["autosize"] is True
    assert "height" not in rendered["layout"]
    assert rendered["layout"]["uirevision"]
    if policy == "preserve":
        assert "width" not in rendered["layout"]
        assert rendered["data"] == source.to_plotly_json()["data"]
        expected = source.to_plotly_json()["layout"]
        actual = dict(rendered["layout"])
        for key in ("height", "width", "autosize", "uirevision"):
            expected.pop(key, None)
            actual.pop(key, None)
        assert actual == expected
    else:
        assert rendered["layout"]["title"].get("text") is None
        assert rendered["layout"]["legend"]["orientation"] == "v"
        assert rendered["layout"]["legend"]["yref"] == "paper"
        assert rendered["layout"]["margin"] == {"t": 48, "r": 24, "b": 58, "l": 72}
        for trace, color, width, size, opacity in zip(
            rendered["data"],
            ("#87958d", "#16835b"),
            (1, 3),
            (4, 6),
            (0.18, 1),
            strict=True,
        ):
            assert trace["line"] == {"color": color, "width": width, "dash": "dash"}
            assert trace["marker"] == {"color": color, "size": size}
            assert trace["opacity"] == opacity
        assert rendered["layout"]["yaxis"] == source.to_plotly_json()["layout"]["yaxis"]


@pytest.mark.parametrize("policy", ["preserve", "dashboard"])
@pytest.mark.parametrize(
    "mapping",
    [
        {"2025": 0},  # selected UWY absent
        {"2025": 0, "2026": 0},  # duplicate indices
        {"2026": -1},
        {"2026": 10},
        {"2026": True},
        {"2026": "0"},
        {"2026": 1},  # unsupported Bar
    ],
)
def test_invalid_mapping_is_rejected_under_both_policies_directly_and_over_http(
    policy, mapping
):
    source = go.Figure([go.Scatter(x=[3], y=[0]), go.Bar(x=[3], y=[1])])
    before = source.to_json()
    with pytest.raises(ValueError, match="Tracker"):
        styled_figure(
            source, "custom", selected="2026", trace_indices=mapping, policy=policy
        )
    payload, error = render_http(mapped_view(source, policy, mapping))
    assert error
    assert stringify_id(ViewAIO.ids.body("custom")) not in payload
    assert source.to_json() == before


@pytest.mark.parametrize(
    "values, expected_paths",
    [
        ((0.0, 1e308), [[(3, 27), (113, 3)]]),
        ((-1e308, 1e308), [[(3, 27), (113, 3)]]),
        ((-1e308, 0.0), [[(3, 27), (113, 3)]]),
        ((0.0, 0.0), [[(3, 27), (113, 27)]]),
        ((7.0, 7.0), [[(3, 3), (113, 3)]]),
        ((-7.0, -7.0), [[(3, 27), (113, 27)]]),
        ((0.0, 5e-324), [[(3, 27), (113, 3)]]),
        ((-5e-324, 5e-324), [[(3, 27), (113, 3)]]),
        ((0.0, None, 2.0, 4.0), [[(3, 27)], [(76.33, 15), (113, 3)]]),
        ((0.0, pd.NA, float("nan"), 4.0), [[(3, 27)], [(113, 3)]]),
        ((None, pd.NA, float("nan")), []),
    ],
    ids=[
        "large-positive",
        "mixed-sign",
        "large-negative",
        "zero",
        "constant-positive",
        "constant-negative",
        "subnormal",
        "mixed-subnormal",
        "interior-gap",
        "missing-markers",
        "all-missing",
    ],
)
def test_both_tracker_sparklines_have_finite_bounded_geometry_over_http(
    values, expected_paths
):
    data = TrackerData(
        tuple(range(1, len(values) + 1)),
        (
            TrackerSeries(
                "2026",
                tuple(range(len(values))),
                0,
                development=values,
                secondary_development=values,
            ),
        ),
        "Amount",
    )
    before = repr(data)
    view = development_tracker(
        "tracker",
        "Tracker",
        lambda choices, context: data,
        years=("2026",),
        first_sparkline_label="First history",
        second_sparkline_label="Second history",
    )
    payload, error = render_http(view)
    assert error == ""
    assert repr(data) == before
    assert data.series[0].development is values
    assert data.series[0].secondary_development is values
    images = [n["props"] for n in nodes(payload) if n.get("type") == "Img"]
    if not expected_paths:
        assert images == []
        empty = [
            n["props"]
            for n in nodes(payload)
            if n["props"].get("className") == "da-sparkline-empty"
        ]
        assert [n["children"] for n in empty] == ["—", "—"]
    else:
        assert [image["alt"] for image in images] == ["First history", "Second history"]
        for image in images:
            svg = ElementTree.fromstring(unquote(image["src"].split(",", 1)[1]))
            assert svg.attrib["viewBox"] == "0 0 116 32"
            paths = [
                [
                    tuple(map(float, point.split(",")))
                    for point in line.attrib["points"].split()
                ]
                for line in svg.findall("{http://www.w3.org/2000/svg}polyline")
            ]
            assert all(
                math.isfinite(c) for path in paths for point in path for c in point
            )
            assert all(
                3 <= x <= 113 and 3 <= y <= 27 for path in paths for x, y in path
            )
            assert paths == expected_paths
