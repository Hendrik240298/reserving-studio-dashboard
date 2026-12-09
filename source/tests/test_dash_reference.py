"""Reference consumer: ordinary preparation and approved-result wiring."""

from copy import deepcopy

import pytest

from reserving_studio_dashboard.examples.calendar_data import prepare_calendar_data
from reserving_studio_dashboard.examples.sensitivity import calculate_sensitivity


def test_approved_rows_replace_only_rows_without_mutating_inputs():
    from reserving_studio_dashboard.examples.reference_data import prepare_data

    base = prepare_calendar_data()
    original = deepcopy(base)
    context = calculate_sensitivity({"ultimate_multiplier": 1.2})
    saved_context = deepcopy(context)
    data = prepare_data(context, base=base)

    assert base == original
    assert context == saved_context
    assert data.histories is base.histories
    assert data.observed_mask is base.observed_mask
    assert data.uwys == base.uwys
    assert data.rows is not context["rows"]
    for source, approved, row in zip(
        base.rows, context["rows"], data.rows, strict=True
    ):
        assert row == approved
        assert row is not approved
        assert row["ultimate"] == pytest.approx(source["ultimate"] * 1.2)
        assert row["incurred"] == source["incurred"]
        assert row["ultimate_gwp"] == source["ultimate_gwp"]


@pytest.mark.parametrize("view", ["% Relative", "EUR Absolute"])
@pytest.mark.parametrize("alpha,spread", [("±8%", 0.08), ("±12%", 0.12), ("±16%", 0.16)])
def test_tracker_keeps_calendar_amounts_and_declared_denominators(view, alpha, spread):
    from reserving_studio_dashboard.examples.reference_data import (
        prepare_incurred_tracker,
    )

    base = prepare_calendar_data()
    context = calculate_sensitivity({"ultimate_multiplier": 1.2})
    before = deepcopy(context)
    choices = {"uwy": "2018", "view": view, "alpha": alpha}
    tracker = prepare_incurred_tracker(choices, context, base=base)

    assert tracker.ages == tuple(range(3, 121, 3))
    assert tuple(series.uwy for series in tracker.series) == base.uwys
    assert tracker.y_label == (
        "Cumulative incurred · EUR"
        if view == "EUR Absolute"
        else "Incurred / selected loss ultimate"
    )
    assert tracker.y_format == (",.0f" if view == "EUR Absolute" else ".0%")
    for i, series in enumerate(tracker.series):
        row = context["rows"][i]
        assert series.primary_value == row["incurred"]
        assert series.ratio == row["ultimate"] / row["ultimate_gwp"]
        for j, value in enumerate(base.histories["incurred"].cumulative[i]):
            assert (series.values[j] is None) == (not base.observed_mask[i][j])
            expected = None if value is None else value / row["ultimate"]
            assert series.development[j] == expected
            assert series.values[j] == (value if view == "EUR Absolute" else expected)
    if view == "EUR Absolute":
        assert not tracker.reference and not tracker.lower and not tracker.upper
    for j, reference in enumerate(tracker.reference):
        known = [i for i in range(len(base.uwys)) if base.observed_mask[i][j]]
        if not known:
            assert reference is tracker.lower[j] is tracker.upper[j] is None
        else:
            pooled = sum(base.histories["incurred"].cumulative[i][j] for i in known)
            denominator = sum(context["rows"][i]["ultimate"] for i in known)
            assert reference == pytest.approx(pooled / denominator)
            assert tracker.lower[j] == pytest.approx(reference * (1 - spread))
            assert tracker.upper[j] == pytest.approx(reference * (1 + spread))
    assert tracker.reference_label == "Pooled observed reference"
    assert tracker.band_label == f"Reference spread · {alpha}"
    assert context == before
    assert (
        prepare_incurred_tracker({**choices, "uwy": "2026"}, context, base=base)
        == tracker
    )


@pytest.mark.parametrize(
    "measure,denominator",
    [("Incurred", "ultimate"), ("GWP", "ultimate_gwp"), ("GEP", "ultimate_gep")],
)
@pytest.mark.parametrize("view", ["% Relative", "EUR Absolute"])
def test_emergence_prepares_actual_selected_measure_from_approved_rows(
    measure, denominator, view
):
    from reserving_studio_dashboard.examples.reference_data import (
        prepare_emergence_data,
    )

    base = prepare_calendar_data()
    context = calculate_sensitivity({"ultimate_multiplier": 1.3})
    data = prepare_emergence_data(
        {"measure": measure, "view": view}, context, base=base
    )
    absolute = view == "EUR Absolute"
    assert data.y_label == (
        f"Cumulative {measure if measure != 'Incurred' else 'incurred'} · EUR"
        if absolute
        else f"{measure} / {'selected loss ultimate' if measure == 'Incurred' else 'premium ultimate'}"
    )
    assert not data.lower and not data.upper
    for i, series in enumerate(data.series):
        for j, value in enumerate(base.histories[measure.lower()].cumulative[i]):
            expected = (
                value
                if absolute or value is None
                else value / context["rows"][i][denominator]
            )
            assert series.values[j] == expected
        assert series.primary_value == context["rows"][i][measure.lower()]
    assert data.reference[-1] is None
    assert data.series[-1].values[0] is not None
    assert data.series[-1].values[3] is None


@pytest.mark.parametrize("measure", ["Incurred", "GWP", "GEP"])
@pytest.mark.parametrize("view", ["% Relative", "EUR Absolute"])
def test_custom_emergence_figure_preserves_meaning_and_uses_shared_cohort_palette(
    measure, view
):
    from reserving_studio_dashboard.examples.reference import build_emergence_figure
    from reserving_studio_dashboard.examples.reference_data import (
        prepare_emergence_data,
    )
    from reserving_studio_dashboard.rendering import PALETTE, styled_figure

    context = calculate_sensitivity({"ultimate_multiplier": 1.2})
    choices = {"measure": measure, "view": view}
    expected = prepare_emergence_data(choices, context)
    figure = build_emergence_figure(choices, context)
    assert len(figure.data) == 11
    for trace, series, color in zip(
        figure.data[:-1], expected.series, PALETTE, strict=True
    ):
        assert trace.name == f"UWY {series.uwy}"
        assert tuple(trace.y) == series.values
        assert tuple(trace.x) == expected.ages
        assert trace.connectgaps is False
        assert trace.line.color == color
    reference = next(
        trace for trace in figure.data if trace.name.startswith("Pooled observed")
    )
    assert tuple(reference.y) == expected.reference
    assert reference.line.dash == "dash"
    assert reference.line.color == "#202a34"
    assert reference.connectgaps is False
    assert figure.layout.yaxis.title.text == expected.y_label
    assert figure.layout.yaxis.tickformat == expected.y_format
    assert figure.layout.xaxis.title.text == "Development · months"
    styled = styled_figure(figure, "test")
    assert styled.layout.yaxis.title.text == expected.y_label
    assert styled.data[-1].line.dash == "dash"


def test_reference_pages_bind_providers_to_approved_results():
    from reserving_studio_dashboard import DataTable, MetricGrid, View
    from reserving_studio_dashboard.examples.reference import (
        build_dashboard,
        portfolio_summary,
    )

    dashboard = build_dashboard()
    assert dashboard.brand == "reserving-studio"
    assert dashboard.description == "Actuarial analytics"
    assert tuple(page.id for page in dashboard.pages) == (
        "details",
        "triangle-data",
        "triangle-analysis",
        "emergence",
        "results",
        "actual-vs-expected",
        "tracker",
        "premium-tracker",
        "components",
    )
    assert tuple(page.label for page in dashboard.pages) == (
        "Details",
        "Triangle Data",
        "Triangle Analysis",
        "Emergence Patterns",
        "Reserving Results",
        "Actual vs Expected",
        "Incurred Tracker",
        "Premium Tracker",
        "Components",
    )
    assert all(page.description for page in dashboard.pages)
    pages = {page.id: page for page in dashboard.pages}
    tracker, emergence, results = (
        pages[key].blocks[0] for key in ("tracker", "emergence", "results")
    )
    assert all(isinstance(view, View) for view in (tracker, emergence, results))
    assert {c.key: c.default for c in tracker.controls} == {
        "uwy": "2026",
        "view": "% Relative",
        "alpha": "±12%",
    }
    assert {c.key: c.default for c in emergence.controls} == {
        "measure": "Incurred",
        "view": "% Relative",
    }
    assert not results.controls
    assert results.title == "Full Triangle Reserving Results · EUR"
    before = calculate_sensitivity({"ultimate_multiplier": 1.0})
    after = calculate_sensitivity({"ultimate_multiplier": 1.2})
    snapshot = deepcopy(after)
    for view in (tracker, emergence, results):
        choices = {control.key: control.default for control in view.controls}
        first = view.provider(choices, before)
        changed = view.provider(choices, after)
        if view is results:
            assert len(changed.blocks) == 1
            (table,) = changed.blocks
            (metrics,) = portfolio_summary({}, after).blocks
            assert isinstance(metrics, MetricGrid)
            assert isinstance(table, DataTable)
            assert tuple(table.rows) == tuple(after["rows"])
            totals = {metric.label: metric.value for metric in metrics.metrics}
            assert totals["Incurred · EUR"] == sum(
                row["incurred"] for row in table.rows
            )
            assert totals["Selected ultimate · EUR"] == sum(
                row["ultimate"] for row in table.rows
            )
            assert totals["IBNR · EUR"] == sum(row["ibnr"] for row in table.rows)
            assert totals["Selected LR · ultimate GWP basis"] == pytest.approx(
                totals["Selected ultimate · EUR"]
                / sum(row["ultimate_gwp"] for row in table.rows)
            )
            assert "EUR" in table.title
            assert (
                portfolio_summary({}, before).blocks[0].metrics[1].value
                != metrics.metrics[1].value
            )
        else:
            assert (
                first.blocks[0].figure.data[0].y != changed.blocks[0].figure.data[0].y
            )
            if view is emergence:
                assert changed.blocks[0].style_policy == "preserve"
    assert after == snapshot


def _components(value):
    if isinstance(value, dict):
        if "props" in value:
            yield value
        for child in value.values():
            yield from _components(child)
    elif isinstance(value, list):
        for child in value:
            yield from _components(child)


def test_app_calculates_only_on_action_and_retains_last_good_result_over_http():
    from reserving_studio_dashboard.examples.reference import (
        build_calculation,
        create_demo_app,
    )

    calls = []

    def calculate(assumptions):
        calls.append(dict(assumptions))
        if assumptions["ultimate_multiplier"] == 1.4:
            raise RuntimeError("private backend details")
        return calculate_sensitivity(assumptions)

    calculation = build_calculation(calculate=calculate)
    assert calculation.page_id == "components"
    assert calculation.title == "Ultimate selection example"
    assert calculation.calculate is calculate
    assert calculation.initial_context == calculate_sensitivity(
        {"ultimate_multiplier": 1.0}
    )
    assert not calls
    app = create_demo_app(calculate=calculate)
    client = app.server.test_client()
    assert client.get("/").status_code == 200
    response = client.get("/_dash-layout")
    assert response.status_code == 200
    layout = response.get_json()
    components = list(_components(layout))
    store = next(
        c["props"]["data"]
        for c in components
        if c["props"].get("id") == "dashboard-context"
    )
    pages = {
        c["props"]["id"]["key"]: c
        for c in components
        if isinstance(c["props"].get("id"), dict)
        and c["props"]["id"].get("component") == "Navigation"
        and c["props"]["id"].get("part") == "page"
    }
    assert pages["details"]["props"]["hidden"] is False
    assert pages["tracker"]["props"]["hidden"] is True
    assert pages["results"]["props"]["hidden"] is True
    for key, page in pages.items():
        found = [c for c in _components(page) if c["props"].get("id") == "da-calculate"]
        assert len(found) == (1 if key == "components" else 0)
    assert not calls
    callback = next(key for key in app.callback_map if "da-calculation-status" in key)

    def post_calculation(multiplier, current, clicks):
        return client.post(
            "/_dash-update-component",
            json={
                "output": callback,
                "outputs": [
                    {"id": "dashboard-context", "property": "data"},
                    {"id": "da-calculation-status", "property": "children"},
                    {"id": "da-calculation-error", "property": "children"},
                ],
                "inputs": [
                    {"id": "da-calculate", "property": "n_clicks", "value": clicks}
                ],
                "state": [
                    {
                        "id": "da-assumption-ultimate_multiplier",
                        "property": "value",
                        "value": multiplier,
                    },
                    {"id": "dashboard-context", "property": "data", "value": current},
                ],
                "changedPropIds": ["da-calculate.n_clicks"],
            },
        )

    updated = post_calculation(1.2, store, 1)
    assert updated.status_code == 200
    approved = updated.get_json()["response"]["dashboard-context"]["data"]
    assert app._da_context_loader(approved) == calculate_sensitivity(
        {"ultimate_multiplier": 1.2}
    )
    assert calls == [{"ultimate_multiplier": 1.2}]
    failed = post_calculation(1.4, approved, 2)
    assert failed.status_code == 200
    assert "dashboard-context" not in failed.get_json()["response"]
    assert "private backend details" not in failed.get_data(as_text=True)
    assert app._da_context_loader(approved)["ultimate_multiplier"] == 1.2
    assert calls == [{"ultimate_multiplier": 1.2}, {"ultimate_multiplier": 1.4}]


def test_standard_preparation_never_constructs_figures_or_mutates_fixture(monkeypatch):
    import plotly.graph_objects as go

    from reserving_studio_dashboard.examples.reference_data import (
        prepare_emergence_data,
        prepare_incurred_tracker,
    )

    def forbid_plotting(*args, **kwargs):
        raise AssertionError("Numerical preparation must not construct a Plotly figure")

    monkeypatch.setattr(go, "Figure", forbid_plotting)
    base = prepare_calendar_data()
    snapshot = deepcopy(base)
    first = calculate_sensitivity({"ultimate_multiplier": 1.0})
    second = calculate_sensitivity({"ultimate_multiplier": 1.2})
    choices = {"view": "% Relative", "alpha": "±12%", "uwy": "2026"}
    before = prepare_incurred_tracker(choices, first, base=base)
    after = prepare_incurred_tracker(choices, second, base=base)
    for old, new in zip(before.series, after.series, strict=True):
        assert old.primary_value == new.primary_value
        assert new.ratio == pytest.approx(old.ratio * 1.2)
        for left, right in zip(old.values, new.values, strict=True):
            assert right is None if left is None else right == pytest.approx(left / 1.2)
    for measure in ("GWP", "GEP"):
        options = {"measure": measure, "view": "% Relative"}
        assert prepare_emergence_data(
            options, first, base=base
        ) == prepare_emergence_data(options, second, base=base)
    assert base == snapshot


def test_preserved_custom_chart_explicitly_reserves_legend_below_evidence():
    from reserving_studio_dashboard.examples.reference import build_emergence_figure
    from reserving_studio_dashboard.rendering import styled_figure

    figure = build_emergence_figure(
        {"measure": "Incurred", "view": "% Relative"},
        calculate_sensitivity({"ultimate_multiplier": 1.0}),
    )
    assert figure.layout.template.layout.plot_bgcolor == "white"
    assert figure.layout.legend.orientation == "h"
    assert figure.layout.legend.yref == "container"
    assert figure.layout.legend.yanchor == "bottom"
    assert figure.layout.margin.b >= 100
    styled = styled_figure(figure, "custom-preserved", policy="preserve")
    assert (
        styled.layout.legend.to_plotly_json() == figure.layout.legend.to_plotly_json()
    )
    assert styled.layout.xaxis.to_plotly_json() == figure.layout.xaxis.to_plotly_json()
    assert styled.layout.yaxis.to_plotly_json() == figure.layout.yaxis.to_plotly_json()


def test_every_display_combination_renders_without_running_calculation():
    from itertools import product
    from math import prod

    from reserving_studio_dashboard import View
    from reserving_studio_dashboard.examples.reference import (
        build_dashboard,
        create_demo_app,
    )
    from test_dash_aio import post_render, render_packet

    def forbid_calculation(assumptions):
        raise AssertionError("Display selection must not calculate")

    app = create_demo_app(calculate=forbid_calculation)
    layout = app.server.test_client().get("/_dash-layout").get_json()
    store = next(
        node["props"]["data"]
        for node in _components(layout)
        if node["props"].get("id") == "dashboard-context"
    )
    count = 0
    for page in build_dashboard().pages:
        view = page.blocks[0]
        if not isinstance(view, View):
            continue
        for values in product(*(control.options for control in view.controls)):
            response = post_render(
                app,
                view,
                values=values,
                keys=tuple(control.key for control in view.controls),
                context=store,
            )
            assert response.status_code == 200, response.text
            payload = render_packet(response, view)
            assert payload["error"] == ""
            assert payload["body"]
            count += 1
    assert count == sum(
        prod(len(control.options) for control in page.blocks[0].controls)
        for page in build_dashboard().pages
        if isinstance(page.blocks[0], View)
    )
