"""Synthetic parity data/definition contracts; browser delivery is a separate gate."""

import importlib.util
from itertools import pairwise

import pytest
from dashboard.blocks import KeyValueList, MetricGrid
from examples.compare_static_dashboards import demo_data


def test_triangle_six_variants_reconcile_anchors_and_preserve_unknown_cells():
    from panel_dashboard.renderer import TableViews

    triangle = tab("triangle-data").blocks
    assert triangle, "Triangle destination has no evidence"
    triangle = triangle[0]
    assert isinstance(triangle, TableViews)
    assert [(c.label, c.selected) for c in triangle.controls] == [
        ("Type", "Incurred"),
        ("View", "Incremental"),
    ]
    assert set(triangle.tables) == {
        (kind, view)
        for kind in ("Incurred", "GWP", "GEP")
        for view in ("Incremental", "Cumulative")
    }
    for kind in ("Incurred", "GWP", "GEP"):
        incremental = triangle.tables[kind, "Incremental"]
        cumulative = triangle.tables[kind, "Cumulative"]
        assert kind in cumulative.title and "Cumulative" in cumulative.title
        assert "EUR" in cumulative.title
        assert cumulative.columns == incremental.columns
        months = [c.key for c in cumulative.columns[1:]]
        assert [c.label for c in cumulative.columns[1:]] == [
            f"{month} months" for month in months
        ]
        expected_total = {"Incurred": 12_400_000, "GWP": 28_000_000, "GEP": 25_200_000}[
            kind
        ]
        assert sum(
            sum(row[m] for m in months if row[m] is not None)
            for row in incremental.rows
        ) == pytest.approx(expected_total)
        for index, (source, inc, cum) in enumerate(
            zip(demo_data().rows, incremental.rows, cumulative.rows)
        ):
            anchor = float(source["incurred" if kind == "Incurred" else "premium"]) * (
                0.9 if kind == "GEP" else 1
            )
            known = len(months) - index
            assert [cum[m] is not None for m in months] == [
                i < known for i in range(len(months))
            ]
            assert [inc[m] is not None for m in months] == [
                i < known for i in range(len(months))
            ]
            assert cum[months[known - 1]] == pytest.approx(anchor)
            assert sum(inc[m] for m in months[:known]) == pytest.approx(anchor)
            for position in range(known):
                assert sum(inc[m] for m in months[: position + 1]) == pytest.approx(
                    cum[months[position]]
                )


def test_analysis_and_emergence_derive_same_incurred_triangle():
    from dashboard.blocks import PlotlyFigure

    blocks = tab("triangles").blocks
    assert blocks, "Triangle Analysis evidence missing"
    assert len(blocks) == 1
    heatmap = blocks[0]
    assert isinstance(heatmap, PlotlyFigure), (
        "Link ratios own the full analytical width; no emergence preview"
    )
    emergence = tab("emergence").blocks[0]
    assert isinstance(emergence, PlotlyFigure)

    triangle = tab("triangle-data").blocks[0].tables["Incurred", "Cumulative"]
    months = [column.key for column in triangle.columns[1:]]
    ratios = heatmap.figure.data[0]
    assert list(ratios.x) == [int(m) for m in months[1:]]
    assert ratios.colorscale
    for index, (row, source) in enumerate(zip(triangle.rows, demo_data().rows)):
        for position, (previous, current) in enumerate(pairwise(months)):
            expected = (
                row[current] / row[previous] if row[current] is not None else None
            )
            if expected is None:
                assert ratios.z[index][position] is None
            else:
                assert ratios.z[index][position] == pytest.approx(expected)
        trace = next(
            trace
            for trace in emergence.figure.data
            if trace.name == f"UWY {row['uwy']}"
        )
        assert list(trace.x) == [int(month) for month in months]
        assert trace.connectgaps is False
        assert list(trace.y) == [
            row[month] / float(source["ultimate"]) if row[month] is not None else None
            for month in months
        ]
    assert "illustrative" in emergence.figure.data[-1].name.lower()
    assert emergence.figure.layout.yaxis.tickformat == ".0%"


def test_results_bridge_has_six_columns_and_exact_snapshot_totals():
    from dashboard.blocks import DataTable

    blocks = tab("reserving").blocks
    assert blocks, "Reserving results missing"
    metrics, results = blocks
    assert isinstance(metrics, MetricGrid) and isinstance(results, DataTable)
    assert {metric.label: metric.value for metric in metrics.metrics} == {
        "Incurred": 12_400_000,
        "Selected Ultimate": 18_000_000,
        "IBNR": 5_600_000,
        "Selected LR": 18_000_000 / 28_000_000,
    }
    assert [column.label for column in results.columns] == [
        "UWY",
        "Incurred",
        "Premium",
        "Selected Ultimate",
        "Selected LR",
        "IBNR",
    ]
    assert sum(row["premium"] for row in results.rows) == 28_000_000
    for row in results.rows:
        assert row["ibnr"] == row["ultimate"] - row["incurred"]
        assert row["lr"] == row["ultimate"] / row["premium"]
    assert sum(row["ibnr"] for row in results.rows) == 5_600_000


def test_claim_sets_are_ranked_threshold_consistent_complete_synthetic_allocations():
    from panel_dashboard.renderer import TableViews

    blocks = tab("claims").blocks
    assert blocks, "Claims sets missing"
    claims = blocks[0]
    assert isinstance(claims, TableViews)
    assert [(c.label, c.selected) for c in claims.controls] == [
        ("Claims Set", "Large Loss")
    ]
    assert set(claims.tables) == {("Large Loss",), ("Attritional",)}
    all_rows = []
    for (kind,), table in claims.tables.items():
        assert [column.label for column in table.columns] == [
            "Claim ID",
            "UWY",
            "Incurred",
            "Classification",
        ]
        assert kind in table.title
        assert not table.description  # Allocation assumptions live in Details.
        amounts = [row["incurred"] for row in table.rows]
        assert amounts == sorted(amounts, reverse=True)
        assert all(row["classification"] == kind for row in table.rows)
        assert all(
            amount > 1_000_000 if kind == "Large Loss" else 0 < amount < 1_000_000
            for amount in amounts
        )
        all_rows.extend(table.rows)
    assert len({row["claim_id"] for row in all_rows}) == len(all_rows)
    for source in demo_data().rows:
        assert (
            sum(row["incurred"] for row in all_rows if row["uwy"] == source["uwy"])
            == source["incurred"]
        )
    assert sum(row["incurred"] for row in all_rows) == 12_400_000


def test_incurred_tracker_has_30_local_combinations_same_known_histories_and_fixed_bands():
    from itertools import product

    from dashboard.blocks import TrackerPanel
    from panel_dashboard.renderer import _validate_tracker

    blocks = tab("tracker").blocks
    assert blocks, "Incurred Tracker missing"
    tracker = blocks[0]
    assert isinstance(tracker, TrackerPanel)
    _validate_tracker(tracker)
    combinations = list(product(*(control.options for control in tracker.controls)))
    assert len(combinations) == 30 and len(tracker.figure_states) == 6
    assert tracker.id == "incurred-tracker"
    assert [row.uwy for row in tracker.rows] == ["2026", "2025", "2024", "2023", "2022"]
    assert [control.selected for control in tracker.controls] == [
        "2025",
        "66.7%",
        "% Relative",
    ]
    cumulative = tab("triangle-data").blocks[0].tables["Incurred", "Cumulative"]
    for state in tracker.figure_states:
        absolute = "view=EUR Absolute" in state.key
        assert state.figure.layout.yaxis.tickformat == (",.0f" if absolute else ".0%")
        for source, history in zip(demo_data().rows, cumulative.rows):
            trace = state.figure.data[state.trace_indices[source["uwy"]]]
            denominator = 1 if absolute else source["ultimate"]
            expected = [
                history[str(month)] / denominator
                if history[str(month)] is not None
                else None
                for month in trace.x
            ]
            for actual, value in zip(trace.y, expected):
                assert (
                    actual is None if value is None else actual == pytest.approx(value)
                )
            assert trace.connectgaps is False
        assert state.figure.data[-2].fillcolor == "rgba(192,57,43,.16)"
        assert state.figure.data[-1].line.color == "#006b3c"
        assert "2025" in state.figure.data[-1].name
    reference = [
        state.figure.data[-1].y
        for state in tracker.figure_states
        if "view=% Relative" in state.key
    ]
    assert reference[0] == reference[1] == reference[2]
    widths = [
        max(state.figure.data[-2].y) - min(state.figure.data[-2].y)
        for state in tracker.figure_states
        if "view=% Relative" in state.key
    ]
    assert widths[0] > widths[1] > widths[2]


def test_premium_tracker_has_20_states_two_distinct_bases_paired_sparks_and_no_loss_ultimate():
    from itertools import product

    from dashboard.blocks import TrackerPanel
    from panel_dashboard.renderer import _validate_tracker

    blocks = tab("premium-tracker").blocks
    assert blocks, "Premium Tracker missing"
    tracker = blocks[0]
    assert isinstance(tracker, TrackerPanel)
    _validate_tracker(tracker)
    assert tracker.id == "premium-development-tracker"
    assert tracker.id != tab("tracker").blocks[0].id
    assert len(list(product(*(control.options for control in tracker.controls)))) == 20
    assert len(tracker.figure_states) == 4
    assert tracker.show_ratio is False
    assert tracker.primary_label == "GWP · EUR"
    assert (tracker.first_sparkline_label, tracker.second_sparkline_label) == (
        "GWP",
        "GEP",
    )
    assert [control.selected for control in tracker.controls] == [
        "2025",
        "GWP",
        "% Relative",
    ]
    triangles = tab("triangle-data").blocks[0].tables
    for row in tracker.rows:
        source = next(source for source in demo_data().rows if source["uwy"] == row.uwy)
        assert row.primary_value == source["premium"] and row.ratio is None
        for kind, spark in [
            ("GWP", row.development),
            ("GEP", row.secondary_development),
        ]:
            history = next(
                history
                for history in triangles[kind, "Cumulative"].rows
                if history["uwy"] == row.uwy
            )
            denominator = source["premium"] * (0.9 if kind == "GEP" else 1)
            months = [
                column.key for column in triangles[kind, "Cumulative"].columns[1:]
            ]
            assert list(spark) == [
                history[month] / denominator if history[month] is not None else None
                for month in months
            ]
    for state in tracker.figure_states:
        kind = "GEP" if "premium_type=GEP" in state.key else "GWP"
        absolute = "view=EUR Absolute" in state.key
        assert kind in state.figure.layout.yaxis.title.text
        assert state.figure.layout.yaxis.tickformat == (",.0f" if absolute else ".0%")
        assert len(state.figure.data) == 5  # no inferred interval/ultimate
        for index, source in enumerate(demo_data().rows):
            trace = state.figure.data[state.trace_indices[source["uwy"]]]
            history = triangles[kind, "Cumulative"].rows[index]
            denominator = (
                1 if absolute else source["premium"] * (0.9 if kind == "GEP" else 1)
            )
            assert list(trace.x) == [3, 6, 9, 12, 15]
            assert list(trace.y) == [
                history[str(month)] / denominator
                if history[str(month)] is not None
                else None
                for month in trace.x
            ]
            assert trace.connectgaps is False
            assert ("EUR" if absolute else "%") in trace.hovertemplate
    relative = {
        state.key.split("|")[0]: state.figure.data[0].y
        for state in tracker.figure_states
        if "view=% Relative" in state.key
    }
    assert relative["premium_type=GWP"] != relative["premium_type=GEP"]


def test_parity_renders_all_blocks_and_keeps_two_independent_uwy_selectors():
    import panel as pn
    from panel_dashboard import parity
    from panel_dashboard.renderer import validate_dashboard

    assert callable(getattr(parity, "build_parity", None)), (
        "Parity render entrypoint missing"
    )
    validate_dashboard(definition())
    view = parity.build_parity()
    selectors = view.select(pn.widgets.Select)
    assert len(selectors) == 9
    years = [
        selector for selector in selectors if selector.label == "Underwriting Year"
    ]
    assert len(years) == 2
    years[0].value = "2022"
    assert years[1].value == "2025"
    years[1].value = "2026"
    assert years[0].value == "2022"
    assert len(view.select(pn.pane.Plotly)) == 4


def test_cli_help_and_export_overwrite_guard(tmp_path):
    import os
    import subprocess
    import sys

    from panel_dashboard import parity

    result = subprocess.run(
        [sys.executable, "-m", "panel_dashboard.parity", "--help"],
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        check=False,
    )
    assert result.returncode == 0
    assert "output" in result.stdout, "CLI output argument missing"
    existing = tmp_path / "existing.html"
    existing.write_text("must not be clobbered")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        parity.export_parity(existing)
    assert existing.read_text() == "must not be clobbered"


def definition():
    assert importlib.util.find_spec("panel_dashboard.parity") is not None, (
        "Parity assembly is missing"
    )
    from panel_dashboard.parity import build_parity_definition

    return build_parity_definition()


def tab(identifier):
    return next(item for item in definition().tabs if item.id == identifier)


def test_analytical_prose_is_consolidated_in_details_not_repeated_per_page():
    from dashboard.blocks import TextBlock
    from panel_dashboard.renderer import TableViews

    dashboard = definition()
    for page in dashboard.tabs:
        assert not page.description
        if page.id == "details":
            continue
        for block in page.blocks:
            children = (
                block.tables.values() if isinstance(block, TableViews) else [block]
            )
            for child in children:
                assert not getattr(child, "description", ""), child
    assert not dashboard.footer
    assumptions = " ".join(
        paragraph
        for block in tab("details").blocks
        if isinstance(block, TextBlock)
        for paragraph in block.paragraphs
    )
    for meaning in (
        "3–15 month",
        "90%",
        "70%",
        "15%",
        "global Blues",
        "totals",
        "fixed",
        "not calibrated",
        "selected-UWY",
    ):
        assert meaning in assumptions


def test_fixed_reference_band_is_labelled_demo_not_probability_calibration():
    from dashboard.blocks import TrackerPanel

    tracker = tab("tracker").blocks[0]
    assert isinstance(tracker, TrackerPanel)
    assert (
        next(control for control in tracker.controls if control.key == "alpha").label
        == "Demo interval"
    )
    for state in tracker.figure_states:
        interval = state.key.split("|")[0].split("=", 1)[1]
        assert state.figure.data[-2].name == f"{interval} demo interval"
        assert (
            state.figure.data[-1].name == "2025 reference profile · illustrative median"
        )


def test_eight_destinations_and_details_configuration():
    dashboard = definition()
    assert [(item.id, item.label) for item in dashboard.tabs] == [
        ("details", "Details"),
        ("triangle-data", "Triangle Data"),
        ("triangles", "Triangle Analysis"),
        ("emergence", "Emergence Patterns"),
        ("reserving", "Reserving Results"),
        ("claims", "Claims Overview"),
        ("tracker", "Incurred Tracker"),
        ("premium-tracker", "Premium Tracker"),
    ]
    assert len({item.id for item in dashboard.tabs}) == 8
    assert dashboard.brand == "reserving-studio"
    assert dashboard.segment == "Synthetic Motor Portfolio"
    sections = {
        item.title: dict(item.values)
        for item in tab("details").blocks
        if isinstance(item, KeyValueList)
    }
    assert sections["Segment Configuration"] == {
        "Segment": dashboard.segment,
        "Threshold (Large Loss)": "EUR 1,000,000",
        "First Underwriting Year": "2022",
        "Last Underwriting Year": "2026",
        "Evaluation Date": "Jun 2026",
    }
    assert (
        sections["Monte Carlo Simulation"]["Simulation Samples"]
        == "10,000 (illustrative; not executed)"
    )
    assert (
        "Generalized Pareto Distribution"
        in sections["Monte Carlo Simulation"]["Severity Distribution"]
    )
    assert sections["Snapshot context"]["Data cutoff"] == "2026-06-30"
    assert not any(isinstance(block, MetricGrid) for block in tab("details").blocks)
