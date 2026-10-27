"""Public application composition and approved-context provider regressions."""

from importlib import import_module
from pathlib import Path

import pytest


def example(name):
    path = Path(__file__).parents[1] / "dash_examples" / f"{name}.py"
    assert path.is_file(), f"Missing Dash example: {name}"
    return import_module(f"dash_examples.{name}")


def test_triangle_provider_preserves_all_six_raw_histories_and_masks():
    module = example("workbench")
    from dashboard.calendar_data import prepare_calendar_data

    data = prepare_calendar_data()
    dashboard = module.build_dashboard()
    view = next(page for page in dashboard.pages if page.id == "triangle-data").blocks[
        0
    ]
    assert {c.key: c.default for c in view.controls} == {
        "type": "Incurred",
        "view": "Incremental",
    }
    for measure in ("Incurred", "GWP", "GEP"):
        for mode in ("Incremental", "Cumulative"):
            result = view.provider({"type": measure, "view": mode}, {})
            (surface,) = result.blocks
            assert surface.triangular
            assert surface.amount_scale == 1_000_000
            assert surface.amount_unit == "EUR m"
            assert [r["uwy"] for r in surface.table.rows] == list(data.uwys)
            history = getattr(data.histories[measure.lower()], mode.lower())
            for row, values in zip(surface.table.rows, history, strict=True):
                assert [row[str(m)] for m in data.development_months] == list(values)


@pytest.mark.parametrize(
    "page_id,prepare",
    [
        ("details", "prepare_details"),
        ("reserving", "prepare_results"),
        ("triangles", "prepare_analysis"),
        ("emergence", "prepare_analysis"),
    ],
)
def test_workbench_static_evidence_reuses_shared_preparation(page_id, prepare):
    from dashboard import calendar_views
    from dashboard.calendar_data import prepare_calendar_data

    dashboard = example("workbench").build_dashboard()
    pages = {page.id: page for page in dashboard.pages}
    assert page_id in pages, f"Missing analytical destination: {page_id}"
    expected = getattr(calendar_views, prepare)(prepare_calendar_data())
    if prepare == "prepare_analysis":
        expected = [expected[0 if page_id == "triangles" else 1]]
    assert list(pages[page_id].blocks) == list(expected)
    assert dashboard.segment == prepare_calendar_data().segment
    assert dashboard.valuation == "2026 Q3"


def test_claims_provider_keeps_threshold_sorting_and_exact_uwy_reconciliation():
    from dashboard.calendar_data import prepare_calendar_data
    from dashboard.calendar_views import prepare_claim_tables

    data = prepare_calendar_data()
    pages = {page.id: page for page in example("workbench").build_dashboard().pages}
    assert "claims" in pages, "Missing claims destination"
    (view,) = pages["claims"].blocks
    assert view.controls[0].default == "Large Loss"
    claims = []
    for kind in ("Large Loss", "Attritional"):
        (surface,) = view.provider({"claims_set": kind}, {}).blocks
        assert not surface.triangular
        assert surface.amount_scale == 1
        assert surface.table == prepare_claim_tables(data)[(kind,)]
        rows = surface.table.rows
        assert list(rows) == sorted(rows, key=lambda r: r["incurred"], reverse=True)
        assert all((r["incurred"] >= 1_000_000) == (kind == "Large Loss") for r in rows)
        claims.extend(rows)
    for row in data.rows:
        assert (
            sum(c["incurred"] for c in claims if c["uwy"] == row["uwy"])
            == row["incurred"]
        )


@pytest.mark.parametrize("premium", [False, True])
def test_tracker_providers_preserve_all_states_and_coherent_selected_amounts(premium):
    from itertools import product

    from dashboard.calendar_data import prepare_calendar_data
    from dashboard.calendar_views import prepare_tracker

    data = prepare_calendar_data()
    page_id = "premium-tracker" if premium else "tracker"
    pages = {p.id: p for p in example("workbench").build_dashboard().pages}
    assert page_id in pages, f"Missing tracker: {page_id}"
    (view,) = pages[page_id].blocks
    defaults = {c.key: c.default for c in view.controls}
    assert defaults == (
        {"uwy": "2026", "premium_type": "GWP", "view": "% Relative"}
        if premium
        else {"uwy": "2026", "alpha": "90%", "view": "% Relative"}
    )
    reference = prepare_tracker(data, premium=premium)
    states = {s.key: s for s in reference.figure_states}
    count = 0
    for values in product(*(c.options for c in view.controls)):
        choices = dict(zip((c.key for c in view.controls), values, strict=True))
        state_key = "|".join(
            f"{key}={choices[key]}" for key in reference.figure_state_controls
        )
        expected = states[state_key]
        result = view.provider(choices, {})
        (figure,) = result.blocks
        assert figure.figure == expected.figure
        assert result.trace_indices == expected.trace_indices
        assert [r.uwy for r in result.rows] == list(reversed(data.uwys))
        assert [r.uwy for r in result.rows if r.selected] == [choices["uwy"]]
        measure = choices["premium_type"].lower() if premium else "incurred"
        for row in result.rows:
            source = next(r for r in data.rows if r["uwy"] == row.uwy)
            assert row.primary_value == source[measure]
        # Caller/rendering edits must never poison another request or app.
        figure.figure.data[0].y = [0]
        again = view.provider(choices, {})
        assert again.blocks[0].figure == expected.figure
        count += 1
    assert count == (40 if premium else 60)
    if premium:
        assert "GWP" not in view.primary_label
        assert view.first_sparkline_label == "GWP / ultimate"
        assert view.second_sparkline_label == "GEP / ultimate"


@pytest.mark.parametrize("name", ["workbench", "studio"])
def test_module_cli_is_explicit_loopback_debug_off(monkeypatch, name):
    from types import SimpleNamespace

    module = example(name)
    assert hasattr(module, "create_demo_app"), "Application factory missing"
    assert hasattr(module, "main"), "Module CLI missing"
    calls = []
    monkeypatch.setattr(
        module,
        "create_demo_app",
        lambda: SimpleNamespace(run=lambda **kwargs: calls.append(kwargs)),
    )
    module.main(["--port", "8877"])
    assert calls == [{"host": "127.0.0.1", "port": 8877, "debug": False}]
    calls.clear()
    module.main([])
    assert calls == [{"host": "127.0.0.1", "port": 8050, "debug": False}]


@pytest.mark.parametrize("name", ["workbench", "studio"])
def test_application_factory_serves_real_dash_layout_without_panel(name):
    import json
    import sys

    module = example(name)
    app = module.create_demo_app()
    client = app.server.test_client()
    assert client.get("/").status_code == 200
    response = client.get("/_dash-layout")
    assert response.status_code == 200
    layout = response.get_json()
    serialized = json.dumps(layout)
    assert "dashboard-context" in serialized
    assert "Synthetic Motor Portfolio" in serialized
    assert "panel" not in sys.modules
    assert app.config.external_scripts == []
    if name == "workbench":
        pages = module.build_dashboard().pages
        assert [(p.id, p.label) for p in pages] == [
            ("details", "Details"),
            ("triangle-data", "Triangle Data"),
            ("triangles", "Triangle Analysis"),
            ("emergence", "Emergence Patterns"),
            ("reserving", "Reserving Results"),
            ("claims", "Claims Overview"),
            ("tracker", "Incurred Tracker"),
            ("premium-tracker", "Premium Tracker"),
        ]
    else:
        dependencies = client.get("/_dash-dependencies").get_json()
        calculation = next(
            d for d in dependencies if "dashboard-context.data" in d["output"]
        )
        assert all(
            "ultimate_multiplier" not in item["id"] for item in calculation["inputs"]
        )
        assert any("ultimate_multiplier" in item["id"] for item in calculation["state"])


def _component_props(tree, identifier):
    if isinstance(tree, dict):
        if tree.get("props", {}).get("id") == identifier:
            return tree["props"]
        for child in tree.values():
            result = _component_props(child, identifier)
            if result is not None:
                return result
    elif isinstance(tree, list):
        for child in tree:
            result = _component_props(child, identifier)
            if result is not None:
                return result
    return None


def _post_calculation(app, value, store, clicks=1):
    callback_id = next(k for k in app.callback_map if "da-calculation-status" in k)
    callback = app.callback_map[callback_id]
    return app.server.test_client().post(
        "/_dash-update-component",
        json={
            "output": callback_id,
            "outputs": [
                {"id": out.component_id, "property": out.component_property}
                for out in callback["output"]
            ],
            "inputs": [{**item, "value": clicks} for item in callback["inputs"]],
            "state": [
                {**item, "value": store if item["id"] == "dashboard-context" else value}
                for item in callback["state"]
            ],
            "changedPropIds": [callback["inputs"][0]["id"] + ".n_clicks"],
        },
    )


def test_studio_real_http_calculation_display_errors_and_session_isolation():
    from test_dash_aio import post_render

    module = example("studio")
    calls = []

    def calculate(assumptions):
        calls.append(dict(assumptions))
        if assumptions["ultimate_multiplier"] == 1.3:
            raise RuntimeError("PRIVATE injected backend detail")
        return module.calculate_sensitivity(assumptions)

    app = module.create_demo_app(calculate=calculate)
    client = app.server.test_client()
    store = _component_props(
        client.get("/_dash-layout").get_json(), "dashboard-context"
    )["data"]
    assert app._da_context_loader(store)["ultimate_multiplier"] == 1.0
    assert not calls
    response = _post_calculation(app, 1.2, store)
    assert response.status_code == 200, response.text
    updated = response.get_json()["response"]["dashboard-context"]["data"]
    assert app._da_context_loader(updated)["ultimate_multiplier"] == 1.2
    assert calls == [{"ultimate_multiplier": 1.2}]
    views = {
        b.id: b
        for p in module.build_dashboard().pages
        for b in p.blocks
        if hasattr(b, "provider")
    }
    for block in views.values():
        choices = {c.key: c.default for c in block.controls}
        result = post_render(
            app,
            block,
            values=tuple(choices.values()),
            keys=tuple(choices),
            context=updated,
        )
        assert result.status_code == 200, result.text
        assert "Unable to update" not in result.text
        assert "da-view-content" in result.text
    table = post_render(
        app,
        views["studio-results"],
        values=("By UWY",),
        keys=("presentation",),
        context=updated,
    )
    assert "rowData" in table.text
    assert str(app._da_context_loader(updated)["rows"][-1]["ultimate"]) in table.text
    assert calls == [{"ultimate_multiplier": 1.2}], (
        "Display callbacks must not calculate"
    )
    fresh_client = app.server.test_client()
    fresh_store = _component_props(
        fresh_client.get("/_dash-layout").get_json(), "dashboard-context"
    )["data"]
    assert app._da_context_loader(fresh_store)["ultimate_multiplier"] == 1.0
    other = module.create_demo_app()
    with pytest.raises(ValueError):
        other._da_context_loader(updated)
    failed = _post_calculation(app, 1.3, updated, clicks=2)
    assert failed.status_code == 200
    assert "dashboard-context" not in failed.get_json()["response"]
    assert "PRIVATE" not in failed.text
    assert app._da_context_loader(updated)["ultimate_multiplier"] == 1.2


@pytest.mark.parametrize(
    "value", [None, True, "1.0", float("nan"), float("inf"), 0.79, 1.41]
)
def test_studio_rejects_invalid_sensitivity_assumptions(value):
    module = example("studio")
    with pytest.raises(ValueError, match="ultimate_multiplier"):
        module._ultimate_multiplier({"ultimate_multiplier": value})


def test_studio_results_provider_uses_only_approved_context_and_display_choice():
    from copy import deepcopy

    from dashboard.blocks import DataTable, MetricGrid

    module = example("studio")
    assert hasattr(module, "build_dashboard"), "Studio composition missing"
    dashboard = module.build_dashboard()
    views = {
        b.id: b for p in dashboard.pages for b in p.blocks if hasattr(b, "provider")
    }
    result_view = views["studio-results"]
    assert {c.key: c.default for c in result_view.controls} == {
        "presentation": "Summary"
    }
    context = module.calculate_sensitivity({"ultimate_multiplier": 1.2})
    original = deepcopy(context)
    (summary,) = result_view.provider({"presentation": "Summary"}, context).blocks
    (table,) = result_view.provider({"presentation": "By UWY"}, context).blocks
    assert isinstance(summary, MetricGrid)
    assert isinstance(table, DataTable)
    values = {m.label: m.value for m in summary.metrics}
    assert values["Selected ultimate · EUR"] == sum(
        r["ultimate"] for r in context["rows"]
    )
    assert values["IBNR · EUR"] == sum(r["ibnr"] for r in context["rows"])
    assert list(table.rows) == context["rows"]
    assert context == original
    # Same block can be rendered against independent session contexts.
    base = module.calculate_sensitivity({"ultimate_multiplier": 1.0})
    assert (
        result_view.provider({"presentation": "By UWY"}, base).blocks[0].rows
        != table.rows
    )


def test_studio_dependent_tracker_reacts_to_context_not_result_display_choice():
    from copy import deepcopy

    from dashboard.calendar_data import prepare_calendar_data

    module = example("studio")
    dashboard = module.build_dashboard()
    views = {
        b.id: b for p in dashboard.pages for b in p.blocks if hasattr(b, "provider")
    }
    assert "studio-emergence" in views, "Second dependent view missing"
    tracker = views["studio-emergence"]
    choices = {c.key: c.default for c in tracker.controls}
    base = module.calculate_sensitivity({"ultimate_multiplier": 1.0})
    changed = module.calculate_sensitivity({"ultimate_multiplier": 1.2})
    before_context = deepcopy(changed)
    original = tracker.provider(choices, base)
    result = tracker.provider(choices, changed)
    data = prepare_calendar_data()
    for i, year in enumerate(data.uwys):
        trace = result.blocks[0].figure.data[result.trace_indices[year]]
        for amount, actual in zip(
            data.histories["incurred"].cumulative[i], trace.y, strict=True
        ):
            assert actual == (
                None
                if amount is None
                else pytest.approx(amount / changed["rows"][i]["ultimate"])
            )
    assert result.blocks[0].figure != original.blocks[0].figure
    selected = next(r for r in result.rows if r.selected)
    assert selected.ratio == changed["rows"][-1]["loss_ratio"]
    assert selected.primary_value == changed["rows"][-1]["incurred"]
    absolute = tracker.provider(dict(choices, view="EUR Absolute", uwy="2018"), changed)
    assert (
        tuple(absolute.blocks[0].figure.data[0].y)
        == data.histories["incurred"].cumulative[0]
    )
    views["studio-results"].provider({"presentation": "By UWY"}, changed)
    assert tracker.provider(choices, changed) == result
    assert changed == before_context


def test_studio_declares_explicit_calculation_seam_and_honest_details():
    module = example("studio")
    calls = []

    def calculate(assumptions):
        calls.append(dict(assumptions))
        return module.calculate_sensitivity(assumptions)

    assert hasattr(module, "build_calculation"), (
        "Calculation action description missing"
    )
    action = module.build_calculation(calculate=calculate)
    assert action.id == "studio-sensitivity"
    assert action.calculate is calculate
    assert action.button_label == "Calculate"
    assert "synthetic" in action.title.lower()
    (assumption,) = action.inputs
    assert (
        assumption.key,
        assumption.default,
        assumption.minimum,
        assumption.maximum,
        assumption.step,
    ) == (
        "ultimate_multiplier",
        1.0,
        0.8,
        1.4,
        0.01,
    )
    assert action.initial_context == module.calculate_sensitivity(
        {"ultimate_multiplier": 1.0}
    )
    assert not calls, (
        "Factory/initial rendering must not execute the injected numerical function"
    )
    dashboard = module.build_dashboard()
    details = next(page for page in dashboard.pages if page.id == "details")
    paragraphs = " ".join(
        paragraph
        for block in details.blocks
        for paragraph in getattr(block, "paragraphs", ())
    )
    assert "synthetic" in paragraphs.lower()
    assert "declared sensitivity" in paragraphs
    assert "not fitted" in paragraphs
    assert "Calculate" in paragraphs


def test_studio_calculation_requires_exact_declared_assumptions():
    module = example("studio")
    for assumptions in ({}, {"ultimate_multiplier": 1.0, "tail": 1.2}):
        with pytest.raises(ValueError, match="ultimate_multiplier"):
            module.calculate_sensitivity(assumptions)
    for value in (0.8, 1, 1.4):
        assert (
            module.calculate_sensitivity({"ultimate_multiplier": value})[
                "ultimate_multiplier"
            ]
            == value
        )


def test_studio_calculation_is_declared_ultimate_sensitivity_with_json_context():
    import json
    from copy import deepcopy

    from dashboard.calendar_data import prepare_calendar_data

    module = example("studio")
    data = prepare_calendar_data()
    original = deepcopy(data.rows)
    assert hasattr(module, "calculate_sensitivity"), "Synthetic calculate seam missing"
    context = module.calculate_sensitivity({"ultimate_multiplier": 1.1})
    assert json.loads(json.dumps(context, allow_nan=False)) == context
    assert context["ultimate_multiplier"] == 1.1
    assert "synthetic" in context["provenance"].lower()
    for source, row in zip(data.rows, context["rows"], strict=True):
        assert row["ultimate"] == pytest.approx(source["ultimate"] * 1.1)
        assert row["ibnr"] == pytest.approx(row["ultimate"] - source["incurred"])
        assert row["loss_ratio"] == pytest.approx(
            row["ultimate"] / source["ultimate_gwp"]
        )
        assert row["incurred_completion"] == pytest.approx(
            source["incurred"] / row["ultimate"]
        )
        for field in ("incurred", "gwp", "gep", "ultimate_gwp", "ultimate_gep", "uwy"):
            assert row[field] == source[field]
    assert data.rows == original
    context["rows"][0]["ultimate"] = -1
    assert (
        module.calculate_sensitivity({"ultimate_multiplier": 1.0})["rows"][0]
        == data.rows[0]
    )
