"""Synthetic reserving slice; uses no production data or model backend.

Export: python -m panel_dashboard.demo path/to/new-panel-dashboard.html
The snapshot totals are shared with the existing comparison fixture. Constructed
histories and illustrative bands are deliberately not production parity evidence.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import panel as pn
import plotly.graph_objects as go
from dashboard.blocks import (
    Control,
    DashboardTab,
    DataTable,
    Grid,
    KeyValueList,
    Metric,
    MetricGrid,
    StaticDashboard,
    TableColumn,
    TextBlock,
    TrackerFigureState,
    TrackerPanel,
    TrackerRow,
)
from examples.compare_static_dashboards import DemoReservingData, demo_data

from .renderer import TriangleTable, render_dashboard

MONTHS = (12, 24, 36, 48, 60)
SHAPE = (0.40, 0.64, 0.79, 0.89, 0.95)


def _triangle_views(data: DemoReservingData):
    """Construct histories with exactly the existing snapshot's latest incurred."""
    incremental, cumulative = [], []
    for index, row in enumerate(data.rows):
        available = len(MONTHS) - index
        incurred = float(row["incurred"])
        previous = 0.0
        inc = {"uwy": row["uwy"]}
        cum = {"uwy": row["uwy"]}
        for position, month in enumerate(MONTHS):
            value = (
                incurred * SHAPE[position] / SHAPE[available - 1]
                if position < available
                else None
            )
            cum[str(month)] = value
            inc[str(month)] = value - previous if value is not None else None
            if value is not None:
                previous = value
        incremental.append(inc)
        cumulative.append(cum)
    columns = [TableColumn("uwy", "UWY")] + [
        TableColumn(str(m), f"{m} months", "amount") for m in MONTHS
    ]
    return TriangleTable(
        "incurred-triangle",
        "Incurred development · EUR",
        DataTable(
            "incremental-triangle",
            "Incremental incurred",
            columns,
            incremental,
            "Each row sums to current incurred. Unobserved future periods are unknown, not zero.",
        ),
        DataTable(
            "cumulative-triangle",
            "Cumulative incurred",
            columns,
            cumulative,
            "The last known cell equals current incurred. Headings sort the embedded view.",
        ),
    )


def _tracker(data: DemoReservingData, triangle: TriangleTable):
    years = [str(row["uwy"]) for row in data.rows]
    rows = []
    for source, cumulative in zip(data.rows, triangle.cumulative.rows):
        ultimate = float(source["ultimate"])
        rows.append(
            TrackerRow(
                str(source["uwy"]),
                ultimate / float(source["premium"]),
                float(source["incurred"]),
                tuple(
                    cumulative[str(m)] / ultimate
                    if cumulative[str(m)] is not None
                    else None
                    for m in MONTHS
                ),
                selected=source["uwy"] == "2025",
            )
        )
    states = []
    benchmark_ultimate = float(
        next(row["ultimate"] for row in data.rows if row["uwy"] == "2025")
    )
    for alpha, spread in [("95%", 0.14), ("66.7%", 0.09), ("50%", 0.05)]:
        for view in ["% Relative", "EUR Absolute"]:
            absolute = view == "EUR Absolute"
            multiplier = benchmark_ultimate if absolute else 1
            figure = go.Figure()
            for row, source in zip(rows, data.rows):
                scale = float(source["ultimate"]) if absolute else 1
                figure.add_trace(
                    go.Scatter(
                        x=MONTHS,
                        y=[
                            v * scale if v is not None else None
                            for v in row.development
                        ],
                        name=f"UWY {row.uwy}",
                        mode="lines+markers",
                        connectgaps=False,
                        line={"color": "#136f78", "width": 1},
                        marker={"size": 7},
                        showlegend=False,
                        hovertemplate="%{x} months<br>%{y:,.0f} EUR<extra>%{fullData.name}</extra>"
                        if absolute
                        else "%{x} months<br>%{y:.1%} of ultimate<extra>%{fullData.name}</extra>",
                    )
                )
            upper = [(value + spread) * multiplier for value in SHAPE]
            lower = [max(0, value - spread) * multiplier for value in SHAPE]
            figure.add_trace(
                go.Scatter(
                    x=list(MONTHS) + list(MONTHS)[::-1],
                    y=upper + lower[::-1],
                    fill="toself",
                    mode="lines",
                    fillcolor="rgba(220,75,75,.12)",
                    line={"width": 0},
                    hoverinfo="skip",
                    name=f"{alpha} illustrative interval",
                )
            )
            figure.add_trace(
                go.Scatter(
                    x=MONTHS,
                    y=[v * multiplier for v in SHAPE],
                    mode="lines",
                    name="2025 reference profile",
                    line={"color": "#16835b", "dash": "dash", "width": 2},
                )
            )
            figure.update_layout(
                template="plotly_white",
                xaxis={"title": "Development · months", "tickvals": MONTHS},
                yaxis={
                    "title": "Cumulative incurred · EUR"
                    if absolute
                    else "Incurred / selected ultimate",
                    "tickformat": ",.0f" if absolute else ".0%",
                    "rangemode": "tozero",
                },
                legend={"orientation": "h", "y": 1.12, "x": 0},
                hovermode="closest",
            )
            states.append(
                TrackerFigureState(
                    f"alpha={alpha}|view={view}",
                    figure,
                    {year: index for index, year in enumerate(years)},
                )
            )
    return TrackerPanel(
        "incurred-tracker",
        "Development comparison",
        list(reversed(rows)),
        [
            Control("Underwriting Year", years, "2025", "uwy"),
            Control("Prediction Interval", ["95%", "66.7%", "50%"], "66.7%", "alpha"),
            Control("View", ["% Relative", "EUR Absolute"], "% Relative", "view"),
        ],
        ("alpha", "view"),
        states,
        "alpha=66.7%|view=% Relative",
        "Select a year to isolate its known development. Other years remain visible for comparison.",
        first_sparkline_label="Known emergence",
    )


def build_demo_definition() -> StaticDashboard:
    """Compose native analytical blocks around an explicit synthetic snapshot."""
    data = demo_data()
    triangle = _triangle_views(data)
    context = KeyValueList(
        "Snapshot context",
        [
            ("Segment", data.segment),
            ("Valuation", data.valuation),
            ("Data cutoff", data.data_cutoff),
            ("Currency / units", "EUR · gross amounts"),
            ("Scenario", "Illustrative selected ultimate"),
            ("Provenance", "Synthetic comparison fixture"),
        ],
    )
    metrics = MetricGrid(
        [
            Metric("Incurred", data.incurred, "amount", "Known losses · EUR"),
            Metric(
                "Selected ultimate",
                data.ultimate,
                "amount",
                "Illustrative selection · EUR",
            ),
            Metric("IBNR", data.ibnr, "amount", "Ultimate less incurred · EUR"),
            Metric(
                "Selected loss ratio",
                data.loss_ratio,
                "percent",
                "Ultimate / written premium",
            ),
        ]
    )
    summary_rows = [
        {
            **row,
            "ibnr": float(row["ultimate"]) - float(row["incurred"]),
            "lr": float(row["ultimate"]) / float(row["premium"]),
        }
        for row in data.rows
    ]
    summary = DataTable(
        "reserving-summary",
        "Reserving bridge · EUR",
        [
            TableColumn("uwy", "UWY"),
            TableColumn("incurred", "Incurred", "amount"),
            TableColumn("ultimate", "Ultimate", "amount"),
            TableColumn("ibnr", "IBNR", "amount"),
            TableColumn("lr", "Selected LR", "percent"),
        ],
        summary_rows,
        "Snapshot totals reconcile to the headline metrics. Click headings to sort.",
    )
    return StaticDashboard(
        "Reserving overview",
        data.segment,
        [
            DashboardTab(
                "tracker",
                "Incurred tracker",
                "Incurred tracker",
                "Known development by underwriting year · prepared synthetic snapshot · EUR gross.",
                [
                    _tracker(data, triangle),
                ],
            ),
            DashboardTab(
                "triangle",
                "Triangle data",
                "Triangle evidence",
                "Inspect the same incurred histories as annual incremental or cumulative amounts.",
                [
                    triangle,
                    TextBlock(
                        "Reading the triangle",
                        [
                            "Incremental cells sum to the current incurred by UWY. The last known cumulative cell reconciles to the same snapshot.",
                            "The lower-right triangle is deliberately unknown. Changing the view must not fill these cells or extrapolate a tail.",
                            "This bounded comparison demonstrates native tabs, table sorting and embedded finite-state selection. It does not establish production parity.",
                        ],
                    ),
                ],
            ),
            DashboardTab(
                "details",
                "Details",
                "Snapshot details",
                "Context, reserving bridge and interpretation for the same prepared snapshot.",
                [
                    context,
                    metrics,
                    Grid(
                        [
                            summary,
                            TextBlock(
                                "Interpretation & limits",
                                [
                                    "Recent underwriting years carry most of the reserve: 2025 and 2026 account for EUR 4.05m of the EUR 5.60m IBNR.",
                                    "Development histories are constructed to reconcile the shared synthetic snapshot. They are not observed production time series.",
                                    "The prediction-interval selector changes an illustrative band around a fixed 2025 reference profile; it is not a calibrated probability estimate. The reference stays fixed when you navigate years.",
                                    "Unknown future development is shown as a gap or dash, never as zero. All selectors choose embedded prepared views; no recalculation service is used.",
                                ],
                            ),
                        ],
                        [62, 38],
                    ),
                ],
            ),
        ],
        footer="Synthetic data · constructed histories · illustrative intervals around a fixed 2025 reference · no production model or backend access. See Details for context and limits.",
    )


def build_demo():
    return render_dashboard(build_demo_definition())


def export_demo(output_path: Path):
    """Use the separately owned offline packager; never clobber an artifact."""
    output_path = Path(output_path)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing HTML: {output_path}")
    from .offline import save_offline

    # Panel defaults to delta-only recording. A cross-product snapshot needs
    # complete patches for every binding, even when a value repeats in the loop.
    with pn.config.set(safe_embed=True):
        return save_offline(
            build_demo(),
            output_path,
            title="Synthetic reserving · Panel comparison",
            max_states=1000,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export_demo(args.output))


if __name__ == "__main__":
    main()
