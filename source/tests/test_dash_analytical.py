"""Data-fed standard blocks: ordinary providers, native View integration."""

from copy import deepcopy
from dataclasses import replace

import dash_dashboard as dd
import pytest


def test_ordinary_data_provider_builds_a_tracker_without_frontend_bookkeeping():
    assert hasattr(dd, "development_tracker"), "standard data-fed tracker is missing"
    calls = []

    def provider(choices, context):
        calls.append((choices.copy(), context.copy()))
        return dd.TrackerData(
            ages=[3, 6, 9],
            series=[
                dd.TrackerSeries(
                    uwy="older",
                    values=[0, None, 4],
                    primary_value=40,
                    ratio=0.4,
                    development=[0, None, 4],
                ),
                dd.TrackerSeries(uwy="newer", values=[1, 2, None], primary_value=20),
            ],
            y_label="Reported amount · GBP",
            y_format=",.0f",
        )

    data = provider({"uwy": "newer", "basis": "absolute"}, {"factor": 2})
    assert data.series[0].values == [0, None, 4]
    calls.clear()
    view = dd.development_tracker(
        "loss",
        "Loss development",
        provider,
        years=["newer", "older"],
        controls=[dd.Choice("basis", "Basis", ["absolute", "relative"], "absolute")],
        primary_label="Paid · GBP",
        show_ratio=False,
        first_sparkline_label="Paid history",
        second_sparkline_label="Claim history",
    )
    assert isinstance(view, dd.View)
    assert not calls, "construction must not execute numerical providers"
    assert view.controls[0] == dd.Choice(
        "uwy", "Underwriting Year", ("newer", "older"), "newer"
    )
    assert view.primary_label == "Paid · GBP" and view.show_ratio is False
    assert view.first_sparkline_label == "Paid history"
    assert view.second_sparkline_label == "Claim history"
    result = view.provider({"uwy": "older", "basis": "absolute"}, {"factor": 2})
    assert calls == [({"uwy": "older", "basis": "absolute"}, {"factor": 2})]
    assert isinstance(result, dd.ViewResult)
    assert [row.uwy for row in result.rows] == ["newer", "older"]
    assert result.rows[1].primary_value == 40 and result.rows[1].ratio == 0.4
    assert list(result.rows[1].development) == [0, None, 4]
    (plot,) = result.blocks
    assert isinstance(plot, dd.PlotlyFigure)
    assert plot.figure.layout.yaxis.title.text == "Reported amount · GBP"
    assert plot.figure.layout.yaxis.tickformat == ",.0f"
    for year, expected in [("older", [0, None, 4]), ("newer", [1, 2, None])]:
        trace = plot.figure.data[result.trace_indices[year]]
        assert list(trace.y) == expected and list(trace.x) == [3, 6, 9]
        assert trace.showlegend is False and trace.connectgaps is False
    from dash_dashboard.rendering import styled_figure

    styled = styled_figure(
        plot.figure, "loss", selected="older", trace_indices=result.trace_indices
    )
    assert styled.data[result.trace_indices["older"]].line.width == 3


def prepared_data(**changes):
    return replace(
        dd.TrackerData(
            ages=[3, 6, 9],
            series=[dd.TrackerSeries("2026", [0, None, 0.4], 40, 0.5, [0, None, 4])],
            y_label="Supplied ratio",
            y_format=".1%",
        ),
        **changes,
    )


def test_reference_and_uncertainty_are_supplied_not_inferred():
    data = prepared_data(
        reference=[0.1, None, 0.3],
        reference_label="Market benchmark",
        lower=[0.1, 0.2, 0.3],
        upper=[0.3, 0.4, 0.5],
        band_label="Supplied 90% interval",
    )
    original = deepcopy(data)
    view = dd.development_tracker("loss", "Loss", lambda c, x: data, years=["2026"])
    result = view.provider({"uwy": "2026"}, {})
    fig = result.blocks[0].figure
    reference = next(t for t in fig.data if t.name == "Market benchmark")
    assert list(reference.y) == [0.1, None, 0.3]
    assert reference.showlegend is True and reference.connectgaps is False
    band = next(t for t in fig.data if t.name == "Supplied 90% interval")
    assert band.fill == "tonexty" and band.showlegend is True
    assert list(band.y) == [0.3, 0.4, 0.5]
    assert list(fig.data[list(fig.data).index(band) - 1].y) == [0.1, 0.2, 0.3]
    cohort = fig.data[result.trace_indices["2026"]]
    assert "Supplied ratio" in cohort.hovertemplate and ".1%" in cohort.hovertemplate
    assert "EUR" not in cohort.hovertemplate
    assert data == original
    cohort.y = [99, 99, 99]
    assert isinstance(result.rows[0].development, tuple)
    again = view.provider({"uwy": "2026"}, {})
    assert list(again.blocks[0].figure.data[again.trace_indices["2026"]].y) == [
        0,
        None,
        0.4,
    ]
    assert data == original
    bare = dd.development_tracker(
        "bare", "Bare", lambda c, x: prepared_data(), years=["2026"]
    ).provider({"uwy": "2026"}, {})
    assert len(bare.blocks[0].figure.data) == 1


@pytest.mark.parametrize(
    "years,default",
    [
        ([], None),
        (["2026", "2026"], None),
        ([2026], None),
        ([True], None),
        ([""], None),
        ("2026", None),
        (["2026"], "2099"),
        (["2026"], ""),
        (["2026"], True),
    ],
)
def test_invalid_year_definitions_fail_without_calling_provider(years, default):
    calls = []
    with pytest.raises(ValueError):
        dd.development_tracker(
            "loss",
            "Loss",
            lambda c, x: calls.append(c),
            years=years,
            default_year=default,
        )
    assert not calls


def test_builder_snapshots_control_options_and_rejects_invalid_controls():
    years, options = ["z", "a"], ["absolute", "relative"]
    view = dd.development_tracker(
        "loss",
        "Loss",
        lambda c, x: None,
        years=years,
        default_year="a",
        controls=[dd.Choice("basis", "Basis", options, "absolute")],
    )
    years.append("later")
    options.append("other")
    assert view.controls[0].options == ("z", "a")
    assert view.controls[0].default == "a"
    assert view.controls[1].options == ("absolute", "relative")
    for controls in [
        [dd.Choice("uwy", "UWY", ["z"], "z")],
        [dd.Choice("basis", "Basis", ["a"], "a")] * 2,
        [dd.Choice("basis", "Basis", ["a"], "b")],
        [dd.Choice("basis", "Basis", ["a", "a"], "a")],
        [dd.Choice("bad.key", "Basis", ["a"], "a")],
    ]:
        with pytest.raises(ValueError):
            dd.development_tracker(
                "loss", "Loss", lambda c, x: None, years=["z"], controls=controls
            )
    for name, provider in [("bad.id", lambda c, x: None), ("loss", None)]:
        with pytest.raises(ValueError):
            dd.development_tracker(name, "Loss", provider, years=["z"])


def test_invalid_direct_choices_do_not_execute_provider():
    calls = []
    view = dd.development_tracker(
        "loss", "Loss", lambda c, x: calls.append(c), years=["2026"]
    )
    for choices in [{}, {"uwy": "2099"}, {"uwy": "2026", "extra": "value"}]:
        with pytest.raises(ValueError):
            view.provider(choices, {})
    assert not calls


def evaluate(data):
    view = dd.development_tracker("loss", "Loss", lambda c, x: data, years=["2026"])
    return view.provider({"uwy": "2026"}, {})


@pytest.mark.parametrize(
    "field,value",
    [
        ("ages", []),
        ("ages", [3, 3, 9]),
        ("ages", [6, 3, 9]),
        ("ages", [0, 6, 9]),
        ("ages", [-3, 6, 9]),
        ("ages", [True, 6, 9]),
        ("ages", [float("inf"), 6, 9]),
        ("ages", [float("nan"), 6, 9]),
        ("ages", [None, 6, 9]),
        ("ages", ["3", 6, 9]),
        ("reference", [1]),
        ("reference", [0, float("inf"), 1]),
        ("reference", [0, True, 1]),
        ("reference", [0, 1e308, 1]),
        ("series", []),
        ("series", ["2026"]),
        ("series", [dd.TrackerSeries("2099", [0, 1, 2], 1)]),
        ("series", [dd.TrackerSeries("2026", [0, 1, 2], 1)] * 2),
        ("series", [dd.TrackerSeries([], [0, 1, 2], 1)]),
        ("y_label", None),
        ("y_format", None),
        ("reference_label", None),
        ("band_label", None),
    ],
)
def test_invalid_prepared_data_is_rejected(field, value):
    with pytest.raises(ValueError):
        evaluate(prepared_data(**{field: value}))


@pytest.mark.parametrize(
    "field,value",
    [
        ("values", [0, 1]),
        ("values", [0, True, 1]),
        ("values", [0, "1", 1]),
        ("values", [0, -float("inf"), 1]),
        ("values", [0, -1e308, 1]),
        ("primary_value", True),
        ("primary_value", float("inf")),
        ("ratio", True),
        ("ratio", 1e308),
        ("ratio", -1e308),
        ("development", [0, True, 1]),
        ("development", [0, float("inf"), 1]),
        ("development", [1]),
        ("secondary_development", [1]),
        ("secondary_development", [0, "1", 1]),
    ],
)
def test_invalid_series_numeric_evidence_is_rejected(field, value):
    data = prepared_data()
    with pytest.raises(ValueError):
        evaluate(replace(data, series=[replace(data.series[0], **{field: value})]))


def test_provider_result_type_is_explicit():
    for data in [None, {}, dd.ViewResult()]:
        with pytest.raises(ValueError, match="TrackerData"):
            evaluate(data)


def test_pandas_missing_is_copied_as_none_but_observed_zero_is_retained():
    import pandas as pd

    data = prepared_data(
        series=[
            dd.TrackerSeries(
                "2026",
                [0, pd.NA, float("nan")],
                pd.NA,
                float("nan"),
                [pd.NA, 0, float("nan")],
                [float("nan"), pd.NA, 0],
            )
        ],
        reference=[pd.NA, float("nan"), 0],
    )
    result = evaluate(data)
    trace = result.blocks[0].figure.data[result.trace_indices["2026"]]
    assert list(trace.y) == [0, None, None]
    row = result.rows[0]
    assert row.primary_value is None and row.ratio is None
    assert row.development == (None, 0, None)
    assert row.secondary_development == (None, None, 0)
    assert data.series[0].values[1] is pd.NA
    assert list(result.blocks[0].figure.data[0].y) == [None, None, 0]


@pytest.mark.parametrize(
    "lower,upper",
    [
        ([0, 0, 0], []),
        ([], [1, 1, 1]),
        ([0], [1, 1, 1]),
        ([0, 2, 0], [1, 1, 1]),
        ([0, None, 0], [1, 1, 1]),
        ([0, 0, 0], [1, None, 1]),
        ([0, True, 0], [1, 1, 1]),
        ([0, 0, 0], [1, float("inf"), 1]),
        ([0, 0, 0], [1, 1e308, 1]),
        ([-1e308, 0, 0], [1e308, 1, 1]),
    ],
)
def test_invalid_or_one_sided_uncertainty_is_rejected(lower, upper):
    with pytest.raises(ValueError):
        evaluate(prepared_data(lower=lower, upper=upper))


def test_uncertainty_is_split_at_missing_bounds_not_filled_across_unknowns():
    import pandas as pd

    result = evaluate(prepared_data(lower=[0, pd.NA, 0.3], upper=[0.2, None, 0.3]))
    bands = [trace for trace in result.blocks[0].figure.data if trace.fill == "tonexty"]
    assert len(bands) == 2
    assert [list(trace.x) for trace in bands] == [[3], [9]]
    assert sum(bool(t.showlegend) for t in bands) == 1
    assert [list(t.y) for t in bands] == [[0.2], [0.3]]
    boundary_traces = result.blocks[0].figure.data[:-1]
    assert all(t.mode == "lines" for t in boundary_traces)
    assert all(t.legendgroup == "uncertainty" for t in boundary_traces)


@pytest.mark.parametrize("format", [".1%", ".2p"])
def test_all_d3_percentage_types_guard_display_overflow(format):
    data = prepared_data(y_format=format)
    data = replace(data, series=[replace(data.series[0], values=[0, 1e308, None])])
    with pytest.raises(ValueError):
        evaluate(data)


def test_absolute_band_width_overflow_is_rejected():
    with pytest.raises(ValueError, match="width"):
        evaluate(prepared_data(y_format="", lower=[-1e308, 0, 0], upper=[1e308, 1, 1]))


def test_triangle_is_a_readable_existing_surface_without_mutating_raw_amounts():
    assert hasattr(dd, "triangle"), "triangle convenience wrapper is missing"
    from dash_dashboard.model import validate_evidence
    from dash_dashboard.rendering import render_block
    from test_dash_aio import components

    table = dd.DataTable(
        "amounts",
        "Development",
        [
            dd.TableColumn("uwy", "UWY"),
            dd.TableColumn("3", "3", "amount"),
            dd.TableColumn("6", "6", "amount"),
        ],
        [{"uwy": "2025", "3": 0, "6": 2500}, {"uwy": "2026", "3": 1250, "6": None}],
    )
    original = deepcopy(table)
    surface = dd.triangle(table, amount_scale=1000, amount_unit="GBP thousands")
    assert surface == dd.TableSurface(
        table, triangular=True, amount_scale=1000, amount_unit="GBP thousands"
    )
    validate_evidence(surface)
    native = list(components(render_block(surface)))
    assert any(getattr(node, "children", None) == "GBP thousands" for node in native)
    assert any(getattr(node, "children", None) == "2.50" for node in native)
    assert table == original and surface.table is table
    for scale in [0, -1, True, float("inf"), 1e-320]:
        with pytest.raises(ValueError):
            dd.triangle(table, amount_scale=scale)
    for invalid in [
        replace(table, rows=list(reversed(table.rows))),
        replace(table, rows=[{"uwy": "2026", "3": None, "6": 1}]),
        replace(table, rows=[{"uwy": "2026", "3": float("inf"), "6": None}]),
    ]:
        with pytest.raises(ValueError):
            dd.triangle(invalid)
    assert table == original


def test_hostile_labels_stay_native_text_and_plotly_labels_are_escaped():
    from html import escape

    from dash import html
    from dash_dashboard.rendering import render_result
    from test_dash_aio import components

    hostile = '<img src=x onerror="alert(1)"> & <b>not markup</b>'
    data = prepared_data(
        series=[replace(prepared_data().series[0], uwy=hostile)],
        y_label=hostile,
        reference=[0, 0.2, 0.3],
        reference_label=hostile,
        lower=[0, 0.1, 0.2],
        upper=[0.1, 0.2, 0.3],
        band_label=hostile,
    )
    view = dd.development_tracker(
        "hostile",
        hostile,
        lambda c, x: data,
        years=[hostile],
        primary_label=hostile,
        first_sparkline_label=hostile,
    )
    result = view.provider({"uwy": hostile}, {})
    fig = result.blocks[0].figure
    assert fig.layout.yaxis.title.text == escape(hostile)
    assert all(t.name == escape(hostile) for t in fig.data if t.name)
    assert hostile not in fig.data[-1].hovertemplate
    nodes = list(components(render_result(result, view, {"uwy": hostile})))
    assert any(
        isinstance(node, html.Button)
        and hostile in node.to_plotly_json()["props"].get("aria-label", "")
        for node in nodes
    )
    assert any(
        isinstance(node, html.Span) and node.children == hostile for node in nodes
    )
    assert not any(isinstance(node, html.Script) for node in nodes)
    imgs = [node for node in nodes if isinstance(node, html.Img)]
    assert imgs and all(node.src.startswith("data:image/svg+xml;") for node in imgs)


def test_real_preparation_function_and_two_standard_views_use_create_app_http_callbacks():
    from dash._utils import stringify_id
    from dash_dashboard.aio import ViewAIO
    from dash_examples.reference_data import prepare_incurred_tracker
    from dashboard.calendar_data import prepare_calendar_data
    from test_dash_aio import post_navigation, post_render
    from test_dash_app import find_component

    base = prepare_calendar_data()
    context = {"rows": [dict(row) for row in base.rows]}
    original = deepcopy((base, context))
    choices = {"uwy": "2026", "view": "EUR Absolute", "alpha": "90%"}
    direct = prepare_incurred_tracker(choices, context, base=base)
    assert direct.series[-1].values == base.histories["incurred"].cumulative[-1]
    assert direct.series[-1].primary_value == base.rows[-1]["incurred"]
    calls = []

    def bind(name):
        def ordinary(choices, approved):
            calls.append((name, choices.copy()))
            return prepare_incurred_tracker(choices, approved, base=base)

        return ordinary

    controls = [
        dd.Choice("view", "View", ["Relative", "EUR Absolute"], "Relative"),
        dd.Choice("alpha", "Spread", ["90%", "95%"], "90%"),
    ]
    first, second = [
        dd.development_tracker(
            name,
            name,
            bind(name),
            years=tuple(reversed(base.uwys)),
            controls=controls,
        )
        for name in ["first", "second"]
    ]
    calculation = dd.Calculation(
        "model",
        "Model",
        [dd.NumberInput("factor", "Factor", 1, 0.5, 2)],
        lambda params: context,
        context,
    )
    app = dd.create_app(
        dd.Dashboard(
            "Test", "Segment", [dd.Page("trackers", "Trackers", [first, second])]
        ),
        calculation=calculation,
    )
    client = app.server.test_client()
    assert client.get("/").status_code == 200
    layout = client.get("/_dash-layout")
    assert layout.status_code == 200
    store = find_component(layout.get_json(), "dashboard-context")["data"]
    assert not calls
    for view, year, mode in [
        (first, "2025", "EUR Absolute"),
        (second, "2026", "Relative"),
        (first, "2024", "Relative"),
    ]:
        response = post_render(
            app,
            view,
            values=(year, mode, "90%"),
            keys=("uwy", "view", "alpha"),
            context=store,
        )
        assert response.status_code == 200, response.text
        payload = response.get_json()["response"]
        assert payload[stringify_id(ViewAIO.ids.error(view.id))]["children"] == ""
        assert stringify_id(ViewAIO.ids.body(view.id)) in payload
        other = second if view is first else first
        assert stringify_id(ViewAIO.ids.body(other.id)) not in payload
        assert calls[-1] == (view.id, {"uwy": year, "view": mode, "alpha": "90%"})
    navigation = post_navigation(
        app,
        first,
        clicked="2025",
        years=("2026", "2025"),
        counts=(0, 1),
        current="2026",
    )
    assert navigation.status_code == 200
    assert (
        navigation.get_json()["response"][
            stringify_id(ViewAIO.ids.control(first.id, "uwy"))
        ]["value"]
        == "2025"
    )
    assert len(calls) == 3, "navigation chooses display state, not model execution"
    assert (base, context) == original
