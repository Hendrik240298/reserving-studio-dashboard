"""Compact calendar-consistent synthetic workbench; no production model execution."""

from __future__ import annotations

import argparse
from pathlib import Path

import panel as pn
from dashboard.blocks import (
    Control,
    DashboardTab,
    StaticDashboard,
)
from dashboard.calendar_views import _pooled_reference as _pooled_reference
from dashboard.calendar_views import _relative as _relative
from dashboard.calendar_views import (
    prepare_analysis,
    prepare_claim_tables,
    prepare_details,
    prepare_results,
    prepare_tracker,
    prepare_triangle_tables,
)

from .calendar_data import prepare_calendar_data
from .renderer import TableViews, render_dashboard

DESTINATIONS = (
    ("details", "Details"),
    ("triangle-data", "Triangle Data"),
    ("triangles", "Triangle Analysis"),
    ("emergence", "Emergence Patterns"),
    ("reserving", "Reserving Results"),
    ("claims", "Claims Overview"),
    ("tracker", "Incurred Tracker"),
    ("premium-tracker", "Premium Tracker"),
)


def build_workbench_definition():
    """Concise composition; all preparation remains outside this entrypoint."""
    data = prepare_calendar_data()
    analysis, emergence = prepare_analysis(data)
    blocks = {
        "details": prepare_details(data),
        "triangle-data": [
            TableViews(
                "triangle-views",
                "Development · months",
                [
                    Control("Type", ["Incurred", "GWP", "GEP"], "Incurred", "type"),
                    Control(
                        "View", ["Incremental", "Cumulative"], "Incremental", "view"
                    ),
                ],
                prepare_triangle_tables(data),
                triangular=True,
                amount_scale=1_000_000,
                amount_unit="EUR m",
            )
        ],
        "triangles": [analysis],
        "emergence": [emergence],
        "reserving": prepare_results(data),
        "claims": [
            TableViews(
                "claims-views",
                "Claims",
                [
                    Control(
                        "Claims Set",
                        ["Large Loss", "Attritional"],
                        "Large Loss",
                        "claims_set",
                    )
                ],
                prepare_claim_tables(data),
            )
        ],
        "tracker": [prepare_tracker(data)],
        "premium-tracker": [prepare_tracker(data, premium=True)],
    }
    return StaticDashboard(
        "Reserving Overview",
        data.segment,
        [
            DashboardTab(key, label, label, "", blocks[key])
            for key, label in DESTINATIONS
        ],
        footer="",
    )


def build_workbench():
    return render_dashboard(build_workbench_definition())


def export_workbench(output_path):
    """Native component-scoped offline snapshot, refusing existing output."""
    from .offline import save_offline

    output_path = Path(output_path)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing HTML: {output_path}")
    with pn.config.set(safe_embed=True):
        return save_offline(
            build_workbench(),
            output_path,
            title="Calendar reserving workbench · synthetic",
            max_states=1000,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export_workbench(args.output))


if __name__ == "__main__":
    main()
