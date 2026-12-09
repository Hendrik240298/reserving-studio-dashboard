"""Synthetic reference evidence: ordinary preparation plus real Dash HTTP paths."""

from copy import deepcopy
from math import isfinite

import pytest

from reserving_studio_dashboard.examples.calendar_data import prepare_calendar_data
from reserving_studio_dashboard.examples.sensitivity import calculate_sensitivity


@pytest.mark.parametrize("measure", ["GWP", "GEP"])
@pytest.mark.parametrize("view", ["% Relative", "EUR Absolute"])
def test_premium_tracker_supplies_selected_ultimate_and_two_normalized_histories(
    measure, view
):
    from reserving_studio_dashboard.examples import reference_data

    prepare = getattr(reference_data, "prepare_premium_tracker", None)
    assert callable(prepare), "Premium tracker needs an ordinary data provider"
    base = prepare_calendar_data()
    original = deepcopy(base)
    context = calculate_sensitivity({"ultimate_multiplier": 1.2})
    saved = deepcopy(context)
    choices = {"measure": measure, "view": view, "uwy": "2026"}
    data = prepare(choices, context, base=base)
    assert tuple(s.uwy for s in data.series) == base.uwys
    assert data.x_label == "Development · months"
    assert not data.lower and not data.upper
    assert data.y_label == (
        f"Cumulative {measure} · EUR"
        if view == "EUR Absolute"
        else f"{measure} / premium ultimate"
    )
    for i, series in enumerate(data.series):
        row = context["rows"][i]
        assert series.primary_value == row["ultimate_" + measure.lower()]
        assert series.ratio is None
        for j, observed in enumerate(base.observed_mask[i]):
            raw = base.histories[measure.lower()].cumulative[i][j]
            expected = (
                raw
                if raw is None or view == "EUR Absolute"
                else raw / series.primary_value
            )
            assert series.values[j] == expected
            assert (series.values[j] is None) == (not observed)
            for history, metric in [
                (series.development, "gwp"),
                (series.secondary_development, "gep"),
            ]:
                amount = base.histories[metric].cumulative[i][j]
                assert history[j] == (
                    None if amount is None else amount / row["ultimate_" + metric]
                )
    if view == "EUR Absolute":
        assert not data.reference
    else:
        assert data.reference[-1] is None
    assert prepare({**choices, "uwy": "2018"}, context, base=base) == data
    assert (
        prepare(choices, calculate_sensitivity({"ultimate_multiplier": 1.0}), base=base)
        == data
    )
    assert context == saved
    assert base == original


@pytest.mark.parametrize("measure", ["Incurred", "GWP", "GEP"])
@pytest.mark.parametrize("view", ["Incremental", "Cumulative"])
def test_triangle_provider_preserves_raw_calendar_and_declares_display_scaling(
    measure, view
):
    from reserving_studio_dashboard import TableSurface
    from reserving_studio_dashboard.examples import reference, reference_data

    prepare = getattr(reference_data, "prepare_triangle_data", None)
    provider = getattr(reference, "triangle_view", None)
    assert callable(prepare), "Triangle selection must be independently callable"
    assert callable(provider), "Triangle data needs a standard View provider"
    base = prepare_calendar_data()
    original = deepcopy(base)
    context = calculate_sensitivity({"ultimate_multiplier": 1.2})
    choices = {"measure": measure, "view": view}
    table = prepare(choices, context, base=base)
    (surface,) = provider(choices, context, base=base).blocks
    assert isinstance(surface, TableSurface)
    assert surface.triangular is True
    assert surface.amount_scale == 1e6
    assert surface.amount_unit == "EUR m"
    assert surface.table == table
    assert tuple(row["uwy"] for row in table.rows) == base.uwys
    assert tuple(c.key for c in table.columns[1:]) == tuple(
        map(str, base.development_months)
    )
    for row, values, mask in zip(
        table.rows,
        getattr(base.histories[measure.lower()], view.lower()),
        base.observed_mask,
        strict=True,
    ):
        for age, amount, observed in zip(
            base.development_months, values, mask, strict=True
        ):
            assert row[str(age)] == amount
            assert (row[str(age)] is None) == (not observed)
    assert (
        prepare(choices, calculate_sensitivity({"ultimate_multiplier": 1.0}), base=base)
        == table
    )
    assert base == original


def test_actual_vs_expected_uses_last_two_masked_increments_and_one_eur_axis():
    from reserving_studio_dashboard.examples import reference, reference_data

    prepare = getattr(reference_data, "prepare_actual_vs_expected", None)
    provider = getattr(reference, "actual_vs_expected_view", None)
    assert callable(prepare), "Actual versus expected must have ordinary preparation"
    assert callable(provider), "Actual versus expected needs a standard View provider"
    base = prepare_calendar_data()
    original = deepcopy(base)
    context = calculate_sensitivity({"ultimate_multiplier": 1.2})
    saved = deepcopy(context)
    data = prepare({}, context, base=base)
    assert tuple(row["uwy"] for row in data["rows"]) == base.uwys
    for i, row in enumerate(data["rows"]):
        observed = [j for j, known in enumerate(base.observed_mask[i]) if known]
        increments = base.histories["incurred"].incremental[i]
        assert row["expected"] == increments[observed[-2]]
        assert row["actual"] == increments[observed[-1]]
        assert row["delta"] == row["actual"] - row["expected"]
        assert all(isfinite(row[key]) for key in ("actual", "expected", "delta"))
    for key in ("actual", "expected", "delta"):
        assert data[key + "_total"] == sum(row[key] for row in data["rows"])
    assert data["delta_ratio"] == pytest.approx(
        data["delta_total"] / data["expected_total"]
    )
    metrics, chart = provider({}, context, base=base).blocks
    assert [m.label for m in metrics.metrics] == [
        "Actual − expected · EUR",
        "Expected total · EUR",
        "Actual total · EUR",
    ]
    assert [m.value for m in metrics.metrics] == [
        data[k] for k in ("delta_total", "expected_total", "actual_total")
    ]
    assert (
        metrics.metrics[0].detail
        == f"{data['delta_ratio']:+.1%} versus expected"
    )
    figure = chart.figure
    assert chart.style_policy == "preserve"
    assert [trace.type for trace in figure.data] == ["bar", "bar", "scatter"]
    assert [trace.name for trace in figure.data] == [
        "Expected",
        "Actual",
        "Actual − expected",
    ]
    for trace, key in zip(figure.data, ("expected", "actual", "delta"), strict=True):
        assert tuple(trace.x) == base.uwys
        assert tuple(trace.y) == tuple(row[key] for row in data["rows"])
        assert trace.yaxis in (None, "y")
    assert figure.layout.barmode == "group"
    assert figure.layout.yaxis.title.text == "Quarterly incurred · EUR"
    assert figure.layout.legend.yref == "paper"
    assert figure.layout.legend.yanchor == "top"
    assert figure.layout.margin.b == 64
    assert figure.layout.margin.t >= 48
    assert (
        prepare({}, calculate_sensitivity({"ultimate_multiplier": 1.0}), base=base)
        == data
    )
    assert context == saved
    assert base == original


def test_primary_reference_exposes_eight_pages_with_real_http_evidence_and_compact_choices():

    from reserving_studio_dashboard import KeyValueList, TextBlock, View
    from reserving_studio_dashboard.examples.reference import (
        build_calculation,
        build_dashboard,
        create_demo_app,
    )
    from test_dash_aio import post_render, render_packet
    from test_dash_reference import _components

    dashboard = build_dashboard()
    pages = {page.id: page for page in dashboard.pages}
    assert len(pages) == 9
    assert dashboard.pages[0].id == "details"
    assert dashboard.description == "Actuarial analytics"
    assert set(pages) == {
        "tracker",
        "details",
        "triangle-data",
        "triangle-analysis",
        "emergence",
        "results",
        "actual-vs-expected",
        "premium-tracker",
        "components",
    }
    details = pages["details"]
    assert isinstance(details.blocks[0], KeyValueList)
    assert any(isinstance(block, TextBlock) for block in details.blocks)
    details_text = " ".join(
        p
        for block in details.blocks
        if isinstance(block, TextBlock)
        for p in block.paragraphs
    )
    assert "previous observed quarter carried forward" in details_text
    assert "not probability coverage" in details_text
    assert len(pages["results"].blocks) == 1
    assert (
        "Compare quarterly incurred with the previous-quarter expectation."
        == pages["actual-vs-expected"].description
    )
    assert "all analytical pages" in build_calculation().description
    premium = pages["premium-tracker"].blocks[0]
    assert premium.primary_label == "Ultimate · EUR"
    assert premium.show_ratio is False
    assert premium.first_sparkline_label == "GWP / ultimate"
    assert premium.second_sparkline_label == "GEP / ultimate"
    controls = {c.key: c for c in premium.controls}
    assert controls["uwy"].options == tuple(reversed(prepare_calendar_data().uwys))
    assert controls["uwy"].default == "2026"
    assert controls["measure"].options == ("GWP", "GEP")
    for page in dashboard.pages:
        for block in page.blocks:
            if isinstance(block, View):
                for control in block.controls:
                    assert control.presentation == (
                        "segmented"
                        if control.key == "view"
                        or (block is premium and control.key == "measure")
                        else "select"
                    )

    def forbidden_calculation(assumptions):
        raise AssertionError("Reading or choosing display evidence must not calculate")

    app = create_demo_app(calculate=forbidden_calculation)
    client = app.server.test_client()
    assert client.get("/").status_code == 200
    response = client.get("/_dash-layout")
    assert response.status_code == 200
    nodes = list(_components(response.get_json()))
    store = next(
        n["props"]["data"] for n in nodes if n["props"].get("id") == "dashboard-context"
    )
    mounted_pages = {
        n["props"]["id"]["key"]
        for n in nodes
        if isinstance(n["props"].get("id"), dict)
        and n["props"]["id"].get("component") == "Navigation"
        and n["props"]["id"].get("part") == "page"
    }
    assert mounted_pages == set(pages)
    for key in ("triangle-data", "actual-vs-expected", "premium-tracker"):
        view = pages[key].blocks[0]
        choices = {c.key: c.default for c in view.controls}
        result = post_render(
            app,
            view,
            values=tuple(choices.values()),
            keys=tuple(choices),
            context=store,
        )
        assert result.status_code == 200, result.text
        payload = render_packet(result, view)
        assert payload["error"] == ""
        body = payload["body"]
        assert body
        if key == "triangle-data":
            assert "EUR m" in result.text
        elif key == "actual-vs-expected":
            assert "Expected total" in result.text and "Actual total" in result.text
        else:
            labels = [n["props"].get("children") for n in _components(body)]
            assert "GWP / ultimate" in labels and "GEP / ultimate" in labels
