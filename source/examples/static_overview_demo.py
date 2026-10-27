"""Generate a self-contained dashboard without any actuarial backend dependency."""

from __future__ import annotations

import argparse
from pathlib import Path

import plotly.graph_objects as go

from dashboard import DashboardPage, DataTable, Metric, MetricGrid, PlotlyFigure, StaticHtmlExporter, TableColumn


def build_demo_page() -> DashboardPage:
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=[12, 24, 36, 48, 60],
            y=[0.42, 0.66, 0.79, 0.88, 0.94],
            mode="lines+markers",
            name="2023",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=[12, 24, 36, 48, 60],
            y=[0.40, 0.63, 0.78, 0.88, 0.95],
            mode="lines",
            name="Expected",
            line={"color": "black", "dash": "dash"},
        )
    )
    figure.update_layout(
        template="plotly_white",
        xaxis_title="Development (Months)",
        yaxis={"title": "% of Ultimate", "tickformat": ".0%"},
    )

    return DashboardPage(
        title="Static Dashboard Builder Demo",
        subtitle="A portable HTML artifact generated from reusable Python blocks.",
        metadata=[("Valuation", "Jun 2026"), ("Data cutoff", "2026-06-30")],
        blocks=[
            MetricGrid(
                [
                    Metric("Incurred", 12_400_000, "amount"),
                    Metric("Selected ultimate", 15_200_000, "amount"),
                    Metric("IBNR", 2_800_000, "amount"),
                    Metric("Selected loss ratio", 0.63, "percent"),
                ]
            ),
            PlotlyFigure("emergence", "Emergence Pattern", figure),
            DataTable(
                "results",
                "Reserving Results",
                [
                    TableColumn("uwy", "UWY"),
                    TableColumn("incurred", "Incurred", "amount"),
                    TableColumn("ultimate", "Selected Ultimate", "amount"),
                    TableColumn("ibnr", "IBNR", "amount"),
                ],
                [
                    {"uwy": "2023", "incurred": 4_200_000, "ultimate": 4_600_000, "ibnr": 400_000},
                    {"uwy": "2024", "incurred": 4_100_000, "ultimate": 5_000_000, "ibnr": 900_000},
                    {"uwy": "2025", "incurred": 4_100_000, "ultimate": 5_600_000, "ibnr": 1_500_000},
                ],
            ),
        ],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path for the generated HTML file")
    args = parser.parse_args()
    destination = StaticHtmlExporter().write(build_demo_page(), args.output)
    print(f"Wrote {destination}")


if __name__ == "__main__":
    main()
