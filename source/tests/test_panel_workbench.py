"""Calendar workbench contracts, independent of the historical parity fixture."""

import importlib.util
from itertools import product

import pytest
from panel_dashboard.calendar_data import prepare_calendar_data


def workbench():
    assert importlib.util.find_spec("panel_dashboard.workbench"), (
        "new workbench entrypoint missing"
    )
    from panel_dashboard import workbench

    return workbench


def test_six_triangle_tables_preserve_raw_calendar_amounts_and_future_masks():
    module = workbench()
    data = prepare_calendar_data()
    tables = module.prepare_triangle_tables(data)
    assert len(tables) == 6
    for (measure, view), table in tables.items():
        assert table.title == f"{view} {measure} · EUR m"
        assert [c.label for c in table.columns] == [
            "UWY",
            *map(str, data.development_months),
        ]
        assert [r["uwy"] for r in table.rows] == list(data.uwys)
        history = getattr(data.histories[measure.lower()], view.lower())
        for row, expected in zip(table.rows, history):
            assert [row[str(m)] for m in data.development_months] == list(expected)


def test_claim_fixture_classifies_by_threshold_and_reconciles_each_uwy():
    data = prepare_calendar_data()
    fixture = workbench().prepare_claim_tables(data)
    claims = [row for table in fixture.values() for row in table.rows]
    for source in data.rows:
        assert (
            sum(r["incurred"] for r in claims if r["uwy"] == source["uwy"])
            == source["incurred"]
        )
    for (kind,), table in fixture.items():
        assert all(
            (r["incurred"] >= 1_000_000) == (kind == "Large Loss") for r in table.rows
        )
    assert any(
        sum(
            r["incurred"] for r in fixture[("Large Loss",)].rows if r["uwy"] == s["uwy"]
        )
        != 0.7 * s["incurred"]
        for s in data.rows
    )


def test_offline_export_native_snapshot_and_overwrite_guard(tmp_path):
    module = workbench()
    path = tmp_path / "calendar.html"
    result = module.export_workbench(path)
    assert result == path
    assert path.stat().st_size > 1_000_000
    assert "Pooled observed reference" in path.read_text()
    with pytest.raises(FileExistsError):
        module.export_workbench(path)


def test_eight_tab_definition_analysis_results_and_details_contract():
    from dashboard.blocks import DataTable, TextBlock
    from panel_dashboard.renderer import validate_dashboard

    module = workbench()
    definition = module.build_workbench_definition()
    data = prepare_calendar_data()
    assert [t.label for t in definition.tabs] == [
        "Details",
        "Triangle Data",
        "Triangle Analysis",
        "Emergence Patterns",
        "Reserving Results",
        "Claims Overview",
        "Incurred Tracker",
        "Premium Tracker",
    ]
    validate_dashboard(definition)
    assert all(not t.description for t in definition.tabs)
    assert not any(
        isinstance(b, TextBlock) for t in definition.tabs[1:] for b in t.blocks
    )
    triangles = definition.tabs[1].blocks[0]
    assert (
        triangles.triangular
        and triangles.amount_scale == 1_000_000
        and triangles.amount_unit == "EUR m"
    )
    assert len(definition.tabs[2].blocks) == 1
    heatmap = definition.tabs[2].blocks[0].figure.data[0]
    assert list(heatmap.y) == list(data.uwys)
    for i, row in enumerate(heatmap.z):
        for j, value in enumerate(row, 1):
            a, b = data.histories["incurred"].cumulative[i][j - 1 : j + 1]
            assert value == (b / a if a and b is not None else None)
    emergence = definition.tabs[3].blocks[0].figure
    assert len(emergence.data) == 11
    assert tuple(emergence.data[-1].y) == tuple(
        module._pooled_reference(data, "incurred")
    )
    result = next(b for b in definition.tabs[4].blocks if isinstance(b, DataTable))
    labels = {c.key: c.label for c in result.columns}
    assert labels["gwp"] == "GWP at cutoff"
    assert labels["ultimate_gwp"] == "Ultimate GWP"
    for row in result.rows:
        assert row["loss_ratio"] == row["ultimate"] / row["ultimate_gwp"]
    assert len(module.build_workbench().select()) > 0


def test_tracker_states_use_full_history_explicit_ultimate_bases_and_pooled_observed_reference():
    module = workbench()
    data = prepare_calendar_data()
    for premium, count in [(False, 60), (True, 40)]:
        tracker = module.prepare_tracker(data, premium=premium)
        assert len(list(product(*(c.options for c in tracker.controls)))) == count
        assert len(tracker.rows) == 10
        for row in tracker.rows:
            source = next(r for r in data.rows if r["uwy"] == row.uwy)
            i = data.uwys.index(row.uwy)
            measure = "gwp" if premium else "incurred"
            denominator = source["ultimate_gwp"] if premium else source["ultimate"]
            assert row.development == tuple(
                None if v is None else v / denominator
                for v in data.histories[measure].cumulative[i]
            )
            assert len(row.development) == 40
        for state in tracker.figure_states:
            chosen = dict(item.split("=", 1) for item in state.key.split("|"))
            measure = chosen["premium_type"].lower() if premium else "incurred"
            absolute = chosen["view"] == "EUR Absolute"
            for year, index in state.trace_indices.items():
                i = data.uwys.index(year)
                denominator = (
                    data.rows[i]["ultimate_" + measure]
                    if premium
                    else data.rows[i]["ultimate"]
                )
                expected = data.histories[measure].cumulative[i]
                assert tuple(state.figure.data[index].x) == data.development_months
                assert list(state.figure.data[index].y) == [
                    v if absolute or v is None else v / denominator for v in expected
                ]
                assert state.figure.data[index].connectgaps is False
            reference = state.figure.data[-1]
            assert "Pooled observed reference" in reference.name
            for j, actual in enumerate(reference.y):
                known = [i for i in range(10) if data.observed_mask[i][j]]
                denom = sum(
                    data.rows[i]["ultimate_" + measure]
                    if premium
                    else data.rows[i]["ultimate"]
                    for i in known
                )
                fraction = (
                    sum(data.histories[measure].cumulative[i][j] for i in known) / denom
                    if known
                    else None
                )
                selected = data.rows[data.uwys.index("2026")]
                scale = (
                    selected["ultimate_" + measure] if premium else selected["ultimate"]
                )
                assert actual == pytest.approx(
                    fraction * scale if absolute and fraction is not None else fraction
                )
