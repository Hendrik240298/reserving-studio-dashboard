"""Reference composition contracts, independent of camera colour and screen data."""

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
from test_dash_refinement import nodes


def test_page_local_calculation_can_follow_analytical_evidence():
    dashboard = Dashboard(
        "Test",
        "Synthetic",
        (Page("results", "Results", (TextBlock("Evidence", ("Ready",)),)),),
    )
    action = Calculation(
        "calc",
        "Assumptions",
        (NumberInput("factor", "Factor", 1, 0.5, 2),),
        lambda x: x,
        {},
        page_id="results",
        position="after",
    )
    layout = (
        create_app(dashboard, calculation=action)
        .server.test_client()
        .get("/_dash-layout")
        .get_json()
    )
    section = next(n for n in nodes(layout) if n["props"].get("className") == "da-page")
    children = section["props"]["children"]
    assert children[1]["props"]["className"] == "da-card da-prose"
    assert children[-1]["props"]["className"] == "da-card da-calculation"
    with pytest.raises(ValueError, match="position"):
        create_app(dashboard, calculation=replace(action, position="floating"))


def test_reference_matches_navigation_and_table_first_results_composition():
    from reserving_studio_dashboard import DataTable, MetricGrid, View
    from reserving_studio_dashboard.examples.reference import (
        build_calculation,
        build_dashboard,
    )

    dashboard = build_dashboard()
    assert [page.label for page in dashboard.pages] == [
        "Details",
        "Triangle Data",
        "Triangle Analysis",
        "Emergence Patterns",
        "Reserving Results",
        "Actual vs Expected",
        "Incurred Tracker",
        "Premium Tracker",
        "Components",
    ]
    pages = {page.id: page for page in dashboard.pages}
    action = build_calculation()
    assert action.position == "before" and action.page_id == "components"
    view = pages["results"].blocks[0]
    evidence = view.provider({}, action.initial_context)
    assert len(evidence.blocks) == 1 and isinstance(evidence.blocks[0], DataTable)
    assert evidence.blocks[0].title == "Full Triangle Reserving Results · EUR"
    summaries = [v for v in pages["details"].blocks if isinstance(v, View)]
    assert len(summaries) == 1
    assert isinstance(
        summaries[0].provider({}, action.initial_context).blocks[0], MetricGrid
    )


def test_actual_expected_uses_compact_upper_left_chart_legend():
    from reserving_studio_dashboard.examples.reference import (
        actual_vs_expected_view,
        build_calculation,
    )

    result = actual_vs_expected_view({}, build_calculation().initial_context)
    figure = result.blocks[1].figure
    assert figure.layout.legend.xref == "paper"
    assert figure.layout.legend.yref == "paper"
    assert figure.layout.legend.yanchor == "top"
    assert figure.layout.legend.x < 0.05
    assert figure.layout.margin.b <= 72
