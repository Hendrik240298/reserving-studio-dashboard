"""Quarterly synthetic reserving workbench using shared analytical preparation."""

from __future__ import annotations

from dataclasses import replace

import plotly.graph_objects as go
from dash_dashboard import (
    Choice,
    Dashboard,
    Page,
    PlotlyFigure,
    TableSurface,
    View,
    ViewResult,
)
from dashboard.calendar_data import prepare_calendar_data
from dashboard.calendar_views import (
    prepare_analysis,
    prepare_claim_tables,
    prepare_details,
    prepare_results,
    prepare_tracker,
    prepare_triangle_tables,
)


def tracker_view(data, *, premium=False):
    """Adapt finite shared display states without changing their calculations."""
    prepared = prepare_tracker(data, premium=premium)
    states = {state.key: state for state in prepared.figure_states}
    source_rows = {row["uwy"]: row for row in data.rows}

    def provide(choices, context):
        key = "|".join(
            f"{key}={choices[key]}" for key in prepared.figure_state_controls
        )
        state = states[key]
        measure = choices["premium_type"].lower() if premium else "incurred"
        rows = tuple(
            replace(
                row,
                primary_value=source_rows[row.uwy][measure],
                selected=row.uwy == choices["uwy"],
            )
            for row in prepared.rows
        )
        return ViewResult(
            blocks=(
                PlotlyFigure(
                    prepared.id + "-figure", prepared.title, go.Figure(state.figure)
                ),
            ),
            rows=rows,
            trace_indices=dict(state.trace_indices),
        )

    return View(
        prepared.id,
        prepared.title,
        provide,
        controls=tuple(
            Choice(c.key, c.label, tuple(c.options), c.selected)
            for c in prepared.controls
        ),
        primary_label="Selected premium · EUR" if premium else prepared.primary_label,
        show_ratio=prepared.show_ratio,
        first_sparkline_label=prepared.first_sparkline_label,
        second_sparkline_label=prepared.second_sparkline_label,
    )


def build_dashboard():
    """Compose prepared evidence; providers perform display selection only."""
    data = prepare_calendar_data()
    tables = prepare_triangle_tables(data)

    def triangles(choices, context):
        table = tables[(choices["type"], choices["view"])]
        return ViewResult(blocks=(TableSurface(table, True, 1_000_000, "EUR m"),))

    triangle_view = View(
        "triangle-views",
        "Development · months",
        triangles,
        controls=(
            Choice("type", "Type", ("Incurred", "GWP", "GEP"), "Incurred"),
            Choice("view", "View", ("Incremental", "Cumulative"), "Incremental"),
        ),
    )
    claim_tables = prepare_claim_tables(data)

    def claims(choices, context):
        return ViewResult(
            blocks=(TableSurface(claim_tables[(choices["claims_set"],)]),)
        )

    claims_view = View(
        "claims-views",
        "Claims",
        claims,
        controls=(
            Choice(
                "claims_set", "Claims Set", ("Large Loss", "Attritional"), "Large Loss"
            ),
        ),
    )
    analysis, emergence = prepare_analysis(data)
    return Dashboard(
        "Reserving Overview",
        data.segment,
        (
            Page("details", "Details", tuple(prepare_details(data))),
            Page("triangle-data", "Triangle Data", (triangle_view,)),
            Page("triangles", "Triangle Analysis", (analysis,)),
            Page("emergence", "Emergence Patterns", (emergence,)),
            Page("reserving", "Reserving Results", tuple(prepare_results(data))),
            Page("claims", "Claims Overview", (claims_view,)),
            Page("tracker", "Incurred Tracker", (tracker_view(data),)),
            Page(
                "premium-tracker",
                "Premium Tracker",
                (tracker_view(data, premium=True),),
            ),
        ),
        valuation=data.valuation,
    )


def create_demo_app():
    """Return a configured app; importing this module starts no server."""
    from dash_dashboard import create_app

    return create_app(build_dashboard())


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8050)
    args = parser.parse_args(argv)
    create_demo_app().run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()
