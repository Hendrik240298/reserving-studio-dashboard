"""Eight-destination synthetic Panel workbench, not production model evidence.

Export (after scoped renderer delivery is ready):
    python -m panel_dashboard.parity path/to/new-parity-dashboard.html
"""

from __future__ import annotations

import argparse
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import panel as pn
import plotly.graph_objects as go
from dashboard.blocks import (
    Control,
    DashboardTab,
    DataTable,
    KeyValueList,
    Metric,
    MetricGrid,
    PlotlyFigure,
    StaticDashboard,
    TableColumn,
    TextBlock,
    TrackerFigureState,
    TrackerPanel,
    TrackerRow,
)
from examples.compare_static_dashboards import demo_data

from .demo import MONTHS, SHAPE, _tracker, _triangle_views
from .renderer import TableViews, render_dashboard

PREMIUM_MONTHS = (3, 6, 9, 12, 15)
PREMIUM_SHAPES = {
    "GWP": (0.45, 0.70, 0.85, 0.95, 1.0),
    "GEP": (0.25, 0.50, 0.72, 0.90, 1.0),
}


def _premium_tables(data):
    """Synthetic premium histories; latest GEP is explicitly assumed 90% of GWP."""
    tables = {}
    columns = [TableColumn("uwy", "UWY")] + [
        TableColumn(str(m), f"{m} months", "amount") for m in PREMIUM_MONTHS
    ]
    for kind, shape in PREMIUM_SHAPES.items():
        incremental, cumulative = [], []
        for index, source in enumerate(data.rows):
            available = len(PREMIUM_MONTHS) - index
            anchor = float(source["premium"]) * (0.9 if kind == "GEP" else 1)
            cum, inc = {"uwy": source["uwy"]}, {"uwy": source["uwy"]}
            previous = 0.0
            for position, month in enumerate(PREMIUM_MONTHS):
                value = (
                    anchor * shape[position] / shape[available - 1]
                    if position < available
                    else None
                )
                cum[str(month)] = value
                inc[str(month)] = value - previous if value is not None else None
                if value is not None:
                    previous = value
            incremental.append(inc)
            cumulative.append(cum)
        for view, rows in [("Incremental", incremental), ("Cumulative", cumulative)]:
            tables[kind, view] = DataTable(
                f"{kind.lower()}-{view.lower()}-triangle",
                f"{view} {kind} · EUR",
                columns,
                rows,
            )
    return tables


def _triangle_tables(incurred, premiums):
    return TableViews(
        "triangle-views",
        "Prepared triangle evidence",
        [
            Control("Type", ["Incurred", "GWP", "GEP"], "Incurred", "type"),
            Control("View", ["Incremental", "Cumulative"], "Incremental", "view"),
        ],
        {
            ("Incurred", "Incremental"): replace(
                incurred.incremental, title="Incremental Incurred · EUR", description=""
            ),
            ("Incurred", "Cumulative"): replace(
                incurred.cumulative, title="Cumulative Incurred · EUR", description=""
            ),
            **premiums,
        },
    )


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


def _analysis(data, incurred):
    cumulative = incurred.cumulative.rows
    ratios = [
        [
            row[str(end)] / row[str(start)]
            if row[str(end)] is not None and row[str(start)] not in (None, 0)
            else None
            for start, end in pairwise(MONTHS)
        ]
        for row in cumulative
    ]
    heatmap = go.Figure(
        go.Heatmap(
            x=MONTHS[1:],
            y=[row["uwy"] for row in cumulative],
            z=ratios,
            colorscale="Blues",
            colorbar={"title": "Link ratio"},
            hoverongaps=False,
            hovertemplate="UWY %{y}<br>Development ending %{x} months<br>Cumulative link ratio %{z:.3f}<extra></extra>",
        )
    )
    heatmap.update_layout(
        template="plotly_white",
        xaxis={"title": "Development ending · months", "tickvals": MONTHS[1:]},
        yaxis={"title": "UWY", "type": "category", "autorange": "reversed"},
    )
    emergence = go.Figure()
    for source, row in zip(data.rows, cumulative):
        emergence.add_trace(
            go.Scatter(
                x=MONTHS,
                y=[
                    row[str(month)] / float(source["ultimate"])
                    if row[str(month)] is not None
                    else None
                    for month in MONTHS
                ],
                name=f"UWY {row['uwy']}",
                mode="lines+markers",
                connectgaps=False,
                hovertemplate="%{x} months<br>%{y:.1%} of selected ultimate<extra>%{fullData.name}</extra>",
            )
        )
    emergence.add_trace(
        go.Scatter(
            x=MONTHS,
            y=SHAPE,
            name="Illustrative expected profile (fixed)",
            mode="lines",
            line={"color": "black", "dash": "dash", "width": 2},
        )
    )
    emergence.update_layout(
        template="plotly_white",
        xaxis={"title": "Development · months", "tickvals": MONTHS},
        yaxis={
            "title": "Incurred / selected ultimate",
            "tickformat": ".0%",
            "rangemode": "tozero",
        },
        legend={"orientation": "h", "y": 1.12, "x": 0},
    )

    return (
        PlotlyFigure(
            "triangle-analysis",
            "Full Triangle",
            heatmap,
        ),
        PlotlyFigure(
            "emergence-pattern",
            "Full Triangle Emergence Pattern",
            emergence,
        ),
    )


def _results(data):
    return [
        MetricGrid(
            [
                Metric("Incurred", data.incurred, "amount", "Known losses · EUR"),
                Metric(
                    "Selected Ultimate",
                    data.ultimate,
                    "amount",
                    "Illustrative selection · EUR",
                ),
                Metric(
                    "IBNR", data.ibnr, "amount", "Selected ultimate less incurred · EUR"
                ),
                Metric(
                    "Selected LR",
                    data.loss_ratio,
                    "percent",
                    "Total selected ultimate / total GWP",
                ),
            ]
        ),
        DataTable(
            "reserving-results",
            "Full Triangle Reserving Results · EUR",
            [
                TableColumn("uwy", "UWY"),
                TableColumn("incurred", "Incurred", "amount"),
                TableColumn("premium", "Premium", "amount"),
                TableColumn("ultimate", "Selected Ultimate", "amount"),
                TableColumn("lr", "Selected LR", "percent"),
                TableColumn("ibnr", "IBNR", "amount"),
            ],
            [
                {
                    **row,
                    "ibnr": float(row["ultimate"]) - float(row["incurred"]),
                    "lr": float(row["ultimate"]) / float(row["premium"]),
                }
                for row in data.rows
            ],
        ),
    ]


def _claims(data):
    """70/15/15 allocation is a UI fixture rule, not an actuarial calibration."""
    rows = {"Large Loss": [], "Attritional": []}
    for source in data.rows:
        for suffix, share, kind in [
            ("L", 0.70, "Large Loss"),
            ("A1", 0.15, "Attritional"),
            ("A2", 0.15, "Attritional"),
        ]:
            rows[kind].append(
                {
                    "claim_id": f"SYN-{source['uwy']}-{suffix}",
                    "uwy": source["uwy"],
                    "incurred": float(source["incurred"]) * share,
                    "classification": kind,
                }
            )
    columns = [
        TableColumn("claim_id", "Claim ID"),
        TableColumn("uwy", "UWY"),
        TableColumn("incurred", "Incurred", "amount"),
        TableColumn("classification", "Classification"),
    ]
    return TableViews(
        "claims-views",
        "Prepared claims sets",
        [
            Control(
                "Claims Set", ["Large Loss", "Attritional"], "Large Loss", "claims_set"
            )
        ],
        {
            (kind,): DataTable(
                f"claims-{kind.lower().replace(' ', '-')}",
                f"{kind} Claims · EUR",
                columns,
                sorted(values, key=lambda row: row["incurred"], reverse=True),
            )
            for kind, values in rows.items()
        },
    )


def _incurred_tracker(data, incurred):
    tracker = _tracker(data, incurred)
    states = []
    for state in tracker.figure_states:
        figure = go.Figure(state.figure)
        for index in state.trace_indices.values():
            figure.data[index].line.color = "#9aa5af"
        figure.data[-2].fillcolor = "rgba(192,57,43,.16)"
        interval = state.key.split("|")[0].split("=", 1)[1]
        figure.data[-2].name = f"{interval} demo interval"
        figure.data[-1].line.color = "#006b3c"
        figure.data[-1].name = "2025 reference profile · illustrative median"
        states.append(replace(state, figure=figure))
    return replace(
        tracker,
        title="Full Triangle",
        figure_states=states,
        controls=[
            replace(control, label="Demo interval")
            if control.key == "alpha"
            else control
            for control in tracker.controls
        ],
        primary_label="Incurred · EUR",
        description="",
    )


def _premium_tracker(data, premiums):
    years = [str(row["uwy"]) for row in data.rows]
    profiles = {}
    for kind in PREMIUM_SHAPES:
        profiles[kind] = [
            [
                row[str(month)]
                / (float(source["premium"]) * (0.9 if kind == "GEP" else 1))
                if row[str(month)] is not None
                else None
                for month in PREMIUM_MONTHS
            ]
            for source, row in zip(data.rows, premiums[kind, "Cumulative"].rows)
        ]
    rows = [
        TrackerRow(
            year,
            None,
            float(source["premium"]),
            profiles["GWP"][index],
            profiles["GEP"][index],
            year == "2025",
        )
        for index, (year, source) in enumerate(zip(years, data.rows))
    ]
    states = []
    for kind in PREMIUM_SHAPES:
        for view in ["% Relative", "EUR Absolute"]:
            absolute = view == "EUR Absolute"
            figure = go.Figure()
            for year, profile, history in zip(
                years, profiles[kind], premiums[kind, "Cumulative"].rows
            ):
                figure.add_trace(
                    go.Scatter(
                        x=PREMIUM_MONTHS,
                        y=[history[str(month)] for month in PREMIUM_MONTHS]
                        if absolute
                        else profile,
                        name=f"UWY {year}",
                        mode="lines+markers",
                        connectgaps=False,
                        line={"color": "#9aa5af", "width": 1},
                        marker={"size": 7},
                        showlegend=False,
                        hovertemplate=f"%{{x}} months<br>%{{y:,.0f}} EUR {kind}<extra>%{{fullData.name}}</extra>"
                        if absolute
                        else f"%{{x}} months<br>%{{y:.1%}} of latest known {kind}<extra>%{{fullData.name}}</extra>",
                    )
                )
            figure.update_layout(
                template="plotly_white",
                xaxis={"title": "Development · months", "tickvals": PREMIUM_MONTHS},
                yaxis={
                    "title": f"Cumulative {kind} · EUR"
                    if absolute
                    else f"{kind} / latest known {kind}",
                    "tickformat": ",.0f" if absolute else ".0%",
                    "rangemode": "tozero",
                },
            )
            states.append(
                TrackerFigureState(
                    f"premium_type={kind}|view={view}",
                    figure,
                    {year: i for i, year in enumerate(years)},
                )
            )
    return TrackerPanel(
        "premium-development-tracker",
        "Premium Tracker",
        list(reversed(rows)),
        [
            Control("Underwriting Year", years, "2025", "uwy"),
            Control("Premium Type", ["GWP", "GEP"], "GWP", "premium_type"),
            Control("View", ["% Relative", "EUR Absolute"], "% Relative", "view"),
        ],
        ("premium_type", "view"),
        states,
        "premium_type=GWP|view=% Relative",
        "",
        show_ratio=False,
        primary_label="GWP · EUR",
        first_sparkline_label="GWP",
        second_sparkline_label="GEP",
    )


def _details(data):
    return [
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
            [
                ("Simulation Samples", "10,000 (illustrative; not executed)"),
                (
                    "Severity Distribution",
                    "Generalized Pareto Distribution (illustrative; not fitted)",
                ),
            ],
        ),
        KeyValueList(
            "Snapshot context",
            [
                ("Data cutoff", data.data_cutoff),
                ("Currency / units", "EUR · gross amounts"),
                ("Scenario", "Illustrative selected ultimate"),
                ("Provenance", "Deterministic synthetic comparison fixture"),
            ],
        ),
        TextBlock(
            "Interpretation & limits",
            [
                "Constructed histories reconcile the synthetic snapshot; they are not observed production time series. Unknown future periods stay missing, never zero.",
                "Demo interval percentages identify fixed illustrative spreads around the 2025 reference profile, not calibrated probability coverage or selected-UWY predictions. No simulation, fitting or model recalculation runs here.",
                "Premium histories use constructed 3–15 month development, not calendar observations. Latest GWP equals snapshot premium; GEP is assumed 90% of GWP with a distinct shape. Relative premium views divide by each UWY's latest known respective premium; navigator amounts stay GWP · EUR. No premium uncertainty band is inferred.",
                "Link ratios divide cumulative incurred at ending development by the previous development, using one global Blues scale; unavailable ratios stay blank. Emergence divides known incurred by selected loss ultimate; the dashed illustrative expected profile is a fixed complete benchmark, not filled observations.",
                "Selected ultimates are illustrative inputs, not computed model outputs. Aggregate loss ratio uses totals (selected ultimate / GWP), not an average of annual ratios.",
                "Claims are a complete demo allocation: one 70% large loss and two 15% attritional claims per UWY. Large Loss > EUR 1m; Attritional < EUR 1m; initially sorted by incurred descending. A deterministic allocation, not actuarial calibration.",
            ],
        ),
    ]


def build_parity_definition() -> StaticDashboard:
    """Keep authoring as composition; preparation belongs in the helpers above."""
    data = demo_data()
    incurred = _triangle_views(data)
    premiums = _premium_tables(data)
    analysis, emergence = _analysis(data, incurred)
    blocks = {
        "details": _details(data),
        "triangle-data": [_triangle_tables(incurred, premiums)],
        "triangles": [analysis],
        "emergence": [emergence],
        "reserving": _results(data),
        "claims": [_claims(data)],
        "tracker": [_incurred_tracker(data, incurred)],
        "premium-tracker": [_premium_tracker(data, premiums)],
    }
    return StaticDashboard(
        "Reserving Overview",
        data.segment,
        [
            DashboardTab(
                identifier,
                label,
                label,
                "",
                blocks[identifier],
            )
            for identifier, label in DESTINATIONS
        ],
        footer="",
    )


def build_parity():
    return render_dashboard(build_parity_definition())


def export_parity(output_path: Path):
    """Use the shared offline packager and its automatic component-scoped export."""
    output_path = Path(output_path)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing HTML: {output_path}")
    from .offline import save_offline

    with pn.config.set(safe_embed=True):
        return save_offline(
            build_parity(),
            output_path,
            title="Synthetic reserving · Panel parity",
            max_states=1000,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export_parity(args.output))


if __name__ == "__main__":
    main()
