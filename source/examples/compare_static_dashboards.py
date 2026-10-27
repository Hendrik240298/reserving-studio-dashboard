"""Generate legacy-style and block-builder dashboards from identical sample data."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import plotly.graph_objects as go

from dashboard import (
    Control,
    ControlBar,
    DashboardPage,
    DashboardTab,
    DataTable,
    Grid,
    KeyValueList,
    Metric,
    MetricGrid,
    PlotlyFigure,
    StaticDashboard,
    StaticHtmlExporter,
    TableColumn,
    TextBlock,
    TrackerFigureState,
    TrackerPanel,
    TrackerRow,
)


@dataclass(frozen=True)
class DemoReservingData:
    """Small synthetic snapshot used only to compare dashboard presentation."""

    segment: str
    valuation: str
    data_cutoff: str
    rows: tuple[dict[str, float | str], ...]

    @property
    def incurred(self) -> float:
        return sum(float(row["incurred"]) for row in self.rows)

    @property
    def premium(self) -> float:
        return sum(float(row["premium"]) for row in self.rows)

    @property
    def ultimate(self) -> float:
        return sum(float(row["ultimate"]) for row in self.rows)

    @property
    def ibnr(self) -> float:
        return self.ultimate - self.incurred

    @property
    def loss_ratio(self) -> float:
        return self.ultimate / self.premium


def demo_data() -> DemoReservingData:
    return DemoReservingData(
        segment="Synthetic Motor Portfolio",
        valuation="Jun 2026",
        data_cutoff="2026-06-30",
        rows=(
            {"uwy": "2022", "incurred": 2_300_000, "premium": 4_700_000, "ultimate": 2_450_000},
            {"uwy": "2023", "incurred": 2_800_000, "premium": 5_400_000, "ultimate": 3_250_000},
            {"uwy": "2024", "incurred": 3_100_000, "premium": 5_900_000, "ultimate": 4_050_000},
            {"uwy": "2025", "incurred": 2_600_000, "premium": 6_100_000, "ultimate": 4_150_000},
            {"uwy": "2026", "incurred": 1_600_000, "premium": 5_900_000, "ultimate": 4_100_000},
        ),
    )


def emergence_figure() -> go.Figure:
    figure = go.Figure()
    development = [12, 24, 36, 48, 60]
    figure.add_trace(
        go.Scatter(
            x=development,
            y=[0.48, 0.70, 0.82, 0.91, 0.96],
            mode="lines+markers",
            name="2023",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=development,
            y=[0.42, 0.63, 0.78, 0.88, 0.94],
            mode="lines+markers",
            name="2024",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=development,
            y=[0.38, 0.59, 0.74, 0.86, 0.94],
            mode="lines+markers",
            name="2025",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=development,
            y=[0.40, 0.64, 0.79, 0.89, 0.95],
            mode="lines",
            name="Expected",
            line={"color": "black", "width": 3, "dash": "dash"},
        )
    )
    figure.update_layout(
        template="plotly_white",
        xaxis_title="Development (Months)",
        yaxis={"title": "% of Ultimate", "tickformat": ".0%"},
        legend={"x": 1.02, "y": 1, "xanchor": "left", "yanchor": "top"},
        margin={"t": 24, "r": 24, "b": 56, "l": 64},
        height=560,
    )
    return figure


def build_block_page(data: DemoReservingData) -> DashboardPage:
    rows = [
        {
            **row,
            "loss_ratio": float(row["ultimate"]) / float(row["premium"]),
            "ibnr": float(row["ultimate"]) - float(row["incurred"]),
        }
        for row in data.rows
    ]
    return DashboardPage(
        title="Reserving Overview",
        subtitle="Block-builder version using the same sample data as the legacy-style page.",
        metadata=[
            ("Segment", data.segment),
            ("Valuation", data.valuation),
            ("Data cutoff", data.data_cutoff),
            ("Artifact", "Synthetic comparison data"),
        ],
        blocks=[
            MetricGrid(
                [
                    Metric("Incurred", data.incurred, "amount"),
                    Metric("Selected ultimate", data.ultimate, "amount"),
                    Metric("IBNR", data.ibnr, "amount"),
                    Metric("Selected loss ratio", data.loss_ratio, "percent"),
                ]
            ),
            PlotlyFigure(
                "emergence",
                "Emergence Pattern",
                emergence_figure(),
                "Incurred losses as a percentage of selected ultimate by underwriting year.",
            ),
            DataTable(
                "results",
                "Reserving Results",
                [
                    TableColumn("uwy", "UWY"),
                    TableColumn("incurred", "Incurred", "amount"),
                    TableColumn("premium", "Premium", "amount"),
                    TableColumn("ultimate", "Selected Ultimate", "amount"),
                    TableColumn("loss_ratio", "Selected LR", "percent"),
                    TableColumn("ibnr", "IBNR", "amount"),
                ],
                rows,
                "Click a heading to sort this embedded table.",
            ),
            TextBlock(
                "Comparison Scope",
                [
                    "Both files contain identical synthetic data and an inline Plotly runtime.",
                    "Only the presentation architecture differs: handwritten legacy-style HTML versus reusable blocks.",
                ],
            ),
        ],
    )


def build_framework_clone(data: DemoReservingData) -> StaticDashboard:
    """Build the production-shaped tab shell from generic presentation blocks."""
    results = _result_rows(data)
    claims = [
        {
            "claim_id": f"CLM-{index:03d}",
            "uwy": row["uwy"],
            "incurred": float(row["incurred"]) * 0.16,
            "classification": "Large Loss",
        }
        for index, row in enumerate(data.rows, start=1)
    ]
    return StaticDashboard(
        title="Reserving Overview",
        segment=data.segment,
        footer="Representative synthetic data. The shell, navigation, and tab structure mirror DashboardStandalone.",
        tabs=[
            DashboardTab(
                "details",
                "Details",
                "Details",
                "Current reserving setup: segment, threshold, underwriting years, and model parameters.",
                [
                    KeyValueList(
                        "Segment Configuration",
                        [
                            ("Segment", data.segment),
                            ("Threshold (Large Loss)", "EUR 1,000,000"),
                            ("First Underwriting Year", "2022"),
                            ("Last Underwriting Year", "2026"),
                            ("Evaluation Date", data.valuation),
                        ],
                    ),
                    KeyValueList(
                        "Monte Carlo Simulation",
                        [("Simulation Samples", "10,000"), ("Severity Distribution", "Generalized Pareto Distribution")],
                    ),
                ],
            ),
            DashboardTab(
                "triangle-data",
                "Triangle Data",
                "Triangle Data",
                "Raw triangle data by loss type; use controls to switch precomputed views.",
                [
                    ControlBar([Control("Type", ["Incurred", "GWP", "GEP"], "Incurred"), Control("View", ["Incremental", "Cumulative"], "Incremental")]),
                    DataTable(
                        "triangle-data-table",
                        "Incremental Incurred",
                        [TableColumn("uwy", "UWY"), TableColumn("month_12", "12", "amount"), TableColumn("month_24", "24", "amount"), TableColumn("month_36", "36", "amount"), TableColumn("month_48", "48", "amount")],
                        [
                            {"uwy": row["uwy"], "month_12": float(row["incurred"]) * 0.30, "month_24": float(row["incurred"]) * 0.25, "month_36": float(row["incurred"]) * 0.20, "month_48": float(row["incurred"]) * 0.15}
                            for row in data.rows
                        ],
                    ),
                ],
            ),
            DashboardTab("triangles", "Triangle Analysis", "Triangle Analysis", "Link ratios by underwriting year and development period, colour-coded by column.", [Grid([PlotlyFigure("triangle-analysis", "Full Triangle", _triangle_figure()), PlotlyFigure("triangle-emergence-preview", "Emergence Preview", emergence_figure())], [68, 32])]),
            DashboardTab("emergence", "Emergence Patterns", "Emergence Patterns", "How incurred losses emerge as a percentage of projected ultimate over development time.", [PlotlyFigure("emergence-pattern", "Full Triangle Emergence Pattern", emergence_figure())]),
            DashboardTab(
                "reserving",
                "Reserving Results",
                "Reserving Results",
                "Ultimate loss estimates and IBNR by underwriting year.",
                [
                    MetricGrid([Metric("Incurred", data.incurred, "amount"), Metric("Selected Ultimate", data.ultimate, "amount"), Metric("IBNR", data.ibnr, "amount"), Metric("Selected LR", data.loss_ratio, "percent")]),
                    DataTable("reserving-results", "Full Triangle Reserving Results", _result_columns(), results),
                ],
            ),
            DashboardTab("claims", "Claims Overview", "Claims Overview", "Claim-level detail for large loss and attritional claims, ranked by incurred.", [ControlBar([Control("Claims Set", ["Large Loss", "Attritional"], "Large Loss")]), DataTable("claims-overview", "Large Loss Claims", [TableColumn("claim_id", "Claim ID"), TableColumn("uwy", "UWY"), TableColumn("incurred", "Incurred", "amount"), TableColumn("classification", "Classification")], claims)]),
            DashboardTab("tracker", "Incurred Tracker", "Incurred Tracker", "Tracks incurred as a percentage of ultimate over development for a selected underwriting year.", [TrackerPanel("incurred-tracker", "Full Triangle", _tracker_rows(data), [Control("Underwriting Year", ["2022", "2023", "2024", "2025", "2026"], "2025", "uwy"), Control("Prediction Interval", ["95%", "66.7%", "50%"], "66.7%", "alpha"), Control("View", ["% Relative", "EUR Absolute"], "% Relative", "view")], ("alpha", "view"), _incurred_tracker_states(), "alpha=66.7%|view=% Relative")]),
            DashboardTab("premium-tracker", "Premium Tracker", "Premium Tracker", "Tracks written or earned premium as a percentage of selected premium over development.", [TrackerPanel("premium-tracker", "Premium Tracker", _premium_tracker_rows(data), [Control("Underwriting Year", ["2022", "2023", "2024", "2025", "2026"], "2025", "uwy"), Control("Premium Type", ["GWP", "GEP"], "GWP", "premium_type"), Control("View", ["% Relative", "EUR Absolute"], "% Relative", "view")], ("premium_type", "view"), _premium_tracker_states(), "premium_type=GWP|view=% Relative", show_ratio=False, primary_label="Ultimate", first_sparkline_label="GWP", second_sparkline_label="GEP")]),
        ],
    )


def _result_columns() -> list[TableColumn]:
    return [
        TableColumn("uwy", "UWY"),
        TableColumn("incurred", "Incurred", "amount"),
        TableColumn("premium", "Premium", "amount"),
        TableColumn("ultimate", "Selected Ultimate", "amount"),
        TableColumn("loss_ratio", "Selected LR", "percent"),
        TableColumn("ibnr", "IBNR", "amount"),
    ]


def _result_rows(data: DemoReservingData) -> list[dict[str, float | str]]:
    return [
        {
            **row,
            "loss_ratio": float(row["ultimate"]) / float(row["premium"]),
            "ibnr": float(row["ultimate"]) - float(row["incurred"]),
        }
        for row in data.rows
    ]


def _tracker_rows(data: DemoReservingData) -> list[TrackerRow]:
    development = {
        "2022": (0.50, 0.71, 0.84, 0.92, 0.97),
        "2023": (0.48, 0.70, 0.82, 0.91, 0.96),
        "2024": (0.42, 0.63, 0.78, 0.88, 0.94),
        "2025": (0.38, 0.59, 0.74, 0.86, 0.94),
        "2026": (0.32, 0.54, 0.70, 0.84, 0.93),
    }
    return [
        TrackerRow(
            uwy=str(row["uwy"]),
            ratio=float(row["ultimate"]) / float(row["premium"]),
            primary_value=float(row["incurred"]),
            development=development[str(row["uwy"])],
            selected=str(row["uwy"]) == "2025",
        )
        for row in reversed(data.rows)
    ]


def _premium_tracker_rows(data: DemoReservingData) -> list[TrackerRow]:
    gwp = {
        "2022": (0.22, 0.48, 0.70, 0.88, 1.00),
        "2023": (0.20, 0.45, 0.68, 0.86, 1.00),
        "2024": (0.18, 0.42, 0.65, 0.84, 1.00),
        "2025": (0.19, 0.42, 0.65, 0.80, 0.93),
        "2026": (0.16, 0.35, 0.54, 0.72, 0.86),
    }
    gep = {
        "2022": (0.12, 0.34, 0.58, 0.80, 0.96),
        "2023": (0.10, 0.30, 0.54, 0.77, 0.95),
        "2024": (0.09, 0.27, 0.50, 0.74, 0.93),
        "2025": (0.08, 0.24, 0.46, 0.69, 0.88),
        "2026": (0.06, 0.18, 0.36, 0.58, 0.78),
    }
    return [
        TrackerRow(
            uwy=str(row["uwy"]),
            ratio=None,
            primary_value=float(row["ultimate"]),
            development=gwp[str(row["uwy"])],
            secondary_development=gep[str(row["uwy"])],
            selected=str(row["uwy"]) == "2025",
        )
        for row in reversed(data.rows)
    ]


def _triangle_figure() -> go.Figure:
    figure = go.Figure(
        go.Heatmap(
            x=[12, 24, 36, 48],
            y=["2022", "2023", "2024", "2025", "2026"],
            z=[[1.12, 1.08, 1.04, 1.02], [1.17, 1.10, 1.05, None], [1.21, 1.12, None, None], [1.26, None, None, None], [None, None, None, None]],
            colorscale="Blues",
            hovertemplate="UWY %{y}<br>Development %{x}<br>Link ratio %{z:.2f}<extra></extra>",
        )
    )
    figure.update_layout(template="plotly_white", height=520, margin={"t": 24, "r": 24, "b": 56, "l": 64})
    return figure


def _incurred_tracker_states() -> list[TrackerFigureState]:
    states: list[TrackerFigureState] = []
    for alpha in ("95%", "66.7%", "50%"):
        for view in ("% Relative", "EUR Absolute"):
            states.append(
                TrackerFigureState(
                    key=f"alpha={alpha}|view={view}",
                    figure=_tracker_figure(alpha, view),
                    trace_indices={"2022": 0, "2023": 1, "2024": 2, "2025": 3, "2026": 4},
                )
            )
    return states


def _tracker_figure(alpha: str, view: str) -> go.Figure:
    series = {
        "2022": (0.50, 0.71, 0.84, 0.92, 0.97),
        "2023": (0.48, 0.70, 0.82, 0.91, 0.96),
        "2024": (0.42, 0.63, 0.78, 0.88, 0.94),
        "2025": (0.38, 0.59, 0.74, 0.86, 0.94),
        "2026": (0.32, 0.54, 0.70, 0.84, 0.93),
    }
    multiplier = 1_000_000 if view == "EUR Absolute" else 1.0
    figure = go.Figure()
    for year, values in series.items():
        figure.add_trace(
            go.Scatter(
                x=[12, 24, 36, 48, 60],
                y=[value * multiplier for value in values],
                mode="lines+markers",
                name=year,
                line={"color": "rgba(160, 160, 160, 0.40)", "width": 1},
                showlegend=False,
            )
        )
    spread = {"95%": 0.14, "66.7%": 0.09, "50%": 0.05}[alpha]
    median = (0.42, 0.63, 0.78, 0.88, 0.95)
    lower = [max(0, value - spread) * multiplier for value in median]
    upper = [min(1.2, value + spread) * multiplier for value in median]
    figure.add_trace(go.Scatter(x=[12, 24, 36, 48, 60, 60, 48, 36, 24, 12], y=upper + lower[::-1], fill="toself", fillcolor="rgba(180, 30, 30, 0.10)", line={"color": "rgba(255,255,255,0)"}, hoverinfo="skip", name=f"{alpha} prediction interval"))
    figure.add_trace(go.Scatter(x=[12, 24, 36, 48, 60], y=[value * multiplier for value in median], mode="lines", name="Median", line={"color": "#1a5e1a", "width": 2, "dash": "dash"}))
    figure.update_layout(template="plotly_white", height=560, xaxis_title="Development (Months)", yaxis={"title": "Cumulative Incurred" if view == "EUR Absolute" else "Incurred as % of Ultimate", "tickformat": ",.0f" if view == "EUR Absolute" else ".0%"}, margin={"t": 24, "r": 24, "b": 56, "l": 64})
    return figure


def _premium_tracker_states() -> list[TrackerFigureState]:
    states: list[TrackerFigureState] = []
    for premium_type in ("GWP", "GEP"):
        for view in ("% Relative", "EUR Absolute"):
            states.append(
                TrackerFigureState(
                    key=f"premium_type={premium_type}|view={view}",
                    figure=_premium_figure(premium_type, view),
                    trace_indices={"2022": 0, "2023": 1, "2024": 2, "2025": 3, "2026": 4},
                )
            )
    return states


def _premium_figure(premium_type: str, view: str) -> go.Figure:
    base = {
        "GWP": {
            "2022": (0.22, 0.48, 0.70, 0.88, 1.00),
            "2023": (0.20, 0.45, 0.68, 0.86, 1.00),
            "2024": (0.18, 0.42, 0.65, 0.84, 1.00),
            "2025": (0.19, 0.42, 0.65, 0.80, 0.93),
            "2026": (0.16, 0.35, 0.54, 0.72, 0.86),
        },
        "GEP": {
            "2022": (0.12, 0.34, 0.58, 0.80, 0.96),
            "2023": (0.10, 0.30, 0.54, 0.77, 0.95),
            "2024": (0.09, 0.27, 0.50, 0.74, 0.93),
            "2025": (0.08, 0.24, 0.46, 0.69, 0.88),
            "2026": (0.06, 0.18, 0.36, 0.58, 0.78),
        },
    }[premium_type]
    multiplier = 10_000_000 if view == "EUR Absolute" else 1.0
    figure = go.Figure()
    for year, values in base.items():
        figure.add_trace(go.Scatter(x=[3, 6, 9, 12, 15], y=[value * multiplier for value in values], mode="lines+markers", name=year, line={"color": "rgba(160, 160, 160, 0.40)", "width": 1}, showlegend=False))
    figure.update_layout(template="plotly_white", height=560, xaxis_title="Development (Months)", yaxis={"title": f"{premium_type} Premium" if view == "EUR Absolute" else f"{premium_type} as % of Selected Premium", "tickformat": ",.0f" if view == "EUR Absolute" else ".0%"}, margin={"t": 24, "r": 24, "b": 56, "l": 64})
    return figure


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path, help="Directory for the two generated HTML files")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = demo_data()
    block_output = args.output_dir / "flat-block-page.html"
    clone_output = args.output_dir / "framework-standalone-clone.html"
    StaticHtmlExporter().write(build_block_page(data), block_output)
    StaticHtmlExporter().write_dashboard(build_framework_clone(data), clone_output)
    print(f"Wrote {block_output}")
    print(f"Wrote {clone_output}")


if __name__ == "__main__":
    main()
