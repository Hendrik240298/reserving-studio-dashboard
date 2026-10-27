"""Eight analytical pages over one approved synthetic calculation result.

Run with ``PYTHONPATH=source .venv-dash/bin/python -m dash_examples.reference``.
The standard tracker consumes data; the emergence chart shows the custom-figure
escape hatch. Neither display path executes the numerical calculation.
"""

from dataclasses import replace
from functools import partial

import plotly.graph_objects as go
from dash_dashboard import (
    Calculation,
    Choice,
    Dashboard,
    KeyValueList,
    Metric,
    MetricGrid,
    NumberInput,
    Page,
    PlotlyFigure,
    TextBlock,
    View,
    ViewResult,
    development_tracker,
    triangle,
)
from dash_dashboard.rendering import PALETTE
from dashboard.calendar_data import prepare_calendar_data
from dashboard.calendar_views import prepare_analysis, prepare_results

from .reference_data import (
    prepare_actual_vs_expected,
    prepare_data,
    prepare_emergence_data,
    prepare_incurred_tracker,
    prepare_premium_tracker,
    prepare_triangle_data,
)
from .studio import calculate_sensitivity


def build_emergence_figure(choices, context, *, base=None):
    """An ordinary Plotly builder over approved, calendar-masked observations."""
    data = prepare_emergence_data(choices, context, base=base)
    figure = go.Figure()
    for series, color in zip(data.series, PALETTE, strict=True):
        figure.add_trace(
            go.Scatter(
                x=data.ages,
                y=series.values,
                name=f"UWY {series.uwy}",
                mode="lines+markers",
                connectgaps=False,
                line={"color": color, "width": 2},
                marker={"color": color, "size": 5},
            )
        )
    figure.add_trace(
        go.Scatter(
            x=data.ages,
            y=data.reference,
            name=data.reference_label,
            mode="lines",
            connectgaps=False,
            line={"color": "#202a34", "dash": "dash", "width": 2},
        )
    )
    figure.update_layout(
        template="plotly_white",
        legend={
            "orientation": "h",
            "xref": "container",
            "yref": "container",
            "y": 0.01,
            "yanchor": "bottom",
            "x": 0.02,
            "maxheight": 0.28,
            "font": {"size": 11},
        },
        margin={"t": 48, "r": 32, "b": 160, "l": 80},
        xaxis={
            "title": "Development · months",
            "tickvals": list(range(12, 121, 12)),
            "range": [0, 123],
        },
        yaxis={
            "title": data.y_label,
            "tickformat": data.y_format,
            "rangemode": "tozero",
        },
    )
    return figure


def emergence_view(choices, context, *, base=None):
    """Use a custom Plotly builder inside the ordinary provider lifecycle."""
    return ViewResult(
        blocks=(
            PlotlyFigure(
                "emergence-comparison",
                "Observed emergence",
                build_emergence_figure(choices, context, base=base),
                style_policy="preserve",
            ),
        )
    )


def triangle_view(choices, context, *, base=None):
    """Wrap selected raw evidence in the standard chronological triangle surface."""
    return ViewResult(
        blocks=(
            triangle(
                prepare_triangle_data(choices, context, base=base),
                amount_scale=1e6,
                amount_unit="EUR m",
            ),
        )
    )


def actual_vs_expected_view(choices, context, *, base=None):
    """Quarterly expected/actual bars and their amount delta on one EUR axis."""
    data = prepare_actual_vs_expected(choices, context, base=base)
    years = [row["uwy"] for row in data["rows"]]
    figure = go.Figure()
    for key, label, color in (
        ("expected", "Expected", "#547a24"),
        ("actual", "Actual", "#006b50"),
    ):
        figure.add_trace(
            go.Bar(
                x=years,
                y=[row[key] for row in data["rows"]],
                name=label,
                marker_color=color,
                hovertemplate="UWY %{x}<br>%{y:,.0f} EUR<extra>%{fullData.name}</extra>",
            )
        )
    figure.add_trace(
        go.Scatter(
            x=years,
            y=[row["delta"] for row in data["rows"]],
            name="Actual − expected",
            mode="lines+markers",
            line={"color": "#202a34", "width": 2},
            marker={"color": "#202a34", "size": 6},
            hovertemplate="UWY %{x}<br>%{y:+,.0f} EUR<extra>%{fullData.name}</extra>",
        )
    )
    figure.update_layout(
        template="plotly_white",
        barmode="group",
        legend={
            "orientation": "h",
            "xref": "paper",
            "yref": "paper",
            "y": 0.99,
            "yanchor": "top",
            "x": 0.01,
            "bgcolor": "rgba(255,255,255,0.9)",
        },
        margin={"t": 48, "r": 32, "b": 64, "l": 80},
        xaxis={"title": "Underwriting year", "type": "category"},
        yaxis={
            "title": "Quarterly incurred · EUR",
            "tickformat": ",.0f",
            "rangemode": "tozero",
        },
    )
    detail = (
        None
        if data["delta_ratio"] is None
        else f"{data['delta_ratio']:+.1%} versus carry-forward baseline"
    )
    return ViewResult(
        blocks=(
            MetricGrid(
                (
                    Metric(
                        "Actual − expected · EUR", data["delta_total"], "amount", detail
                    ),
                    Metric("Expected total · EUR", data["expected_total"], "amount"),
                    Metric("Actual total · EUR", data["actual_total"], "amount"),
                )
            ),
            PlotlyFigure(
                "actual-expected-comparison",
                "Quarterly comparison",
                figure,
                style_policy="preserve",
            ),
        )
    )


def portfolio_position(choices, context, *, base=None):
    """Table-first results; headline totals are available on Details."""
    table = prepare_results(prepare_data(context, base=base))[1]
    return ViewResult(
        blocks=(replace(table, title="Full Triangle Reserving Results · EUR"),)
    )


def portfolio_summary(choices, context, *, base=None):
    """Keep approved totals available without displacing the results table."""
    return ViewResult(blocks=(prepare_results(prepare_data(context, base=base))[0],))


def triangle_analysis_view(choices, context, *, base=None):
    """Observed adjacent-age link ratios; no fitted numerical model."""
    return ViewResult(blocks=(prepare_analysis(prepare_data(context, base=base))[0],))


def build_dashboard():
    """Compose analytical definitions; no frontend mechanisms belong here."""
    base = prepare_calendar_data()
    amount_view = Choice(
        "view",
        "View",
        ("% Relative", "EUR Absolute"),
        "% Relative",
        presentation="segmented",
    )
    tracker = development_tracker(
        "incurred-tracker",
        "Incurred development",
        partial(prepare_incurred_tracker, base=base),
        years=tuple(reversed(base.uwys)),
        default_year="2026",
        controls=(
            Choice("alpha", "Demo interval", ("80%", "90%", "95%"), "90%"),
            amount_view,
        ),
        primary_label="Incurred · EUR",
        first_sparkline_label="Incurred / ultimate",
    )
    emergence = View(
        "emergence-patterns",
        "Observed emergence",
        partial(emergence_view, base=base),
        controls=(
            Choice("measure", "Measure", ("Incurred", "GWP", "GEP"), "Incurred"),
            amount_view,
        ),
    )
    triangle_data = View(
        "triangle-data-view",
        "Full triangle",
        partial(triangle_view, base=base),
        controls=(
            Choice("measure", "Type", ("Incurred", "GWP", "GEP"), "Incurred"),
            Choice(
                "view",
                "View",
                ("Incremental", "Cumulative"),
                "Incremental",
                presentation="segmented",
            ),
        ),
    )
    premium = development_tracker(
        "premium-development",
        "Premium development",
        partial(prepare_premium_tracker, base=base),
        years=tuple(reversed(base.uwys)),
        default_year="2026",
        controls=(
            Choice(
                "measure",
                "Premium type",
                ("GWP", "GEP"),
                "GWP",
                presentation="segmented",
            ),
            amount_view,
        ),
        primary_label="Ultimate · EUR",
        show_ratio=False,
        first_sparkline_label="GWP / ultimate",
        second_sparkline_label="GEP / ultimate",
    )
    actual_expected = View(
        "actual-expected",
        "Quarterly comparison",
        partial(actual_vs_expected_view, base=base),
    )
    results = View(
        "portfolio-position",
        "Full Triangle Reserving Results · EUR",
        partial(portfolio_position, base=base),
    )
    totals = View(
        "portfolio-summary", "Portfolio totals", partial(portfolio_summary, base=base)
    )
    analysis = View(
        "triangle-analysis",
        "Observed link ratios",
        partial(triangle_analysis_view, base=base),
    )
    return Dashboard(
        "Reserving overview",
        base.segment,
        pages=(
            Page(
                "details",
                "Details",
                (
                    KeyValueList(
                        "Snapshot context",
                        (
                            ("Segment", base.segment),
                            ("Valuation", base.valuation),
                            ("Data cutoff", base.data_cutoff),
                            ("Underwriting years", f"{base.uwys[0]}–{base.uwys[-1]}"),
                            (
                                "Calendar",
                                "Annual Jan-1 UWYs · quarterly ages 3–120 months",
                            ),
                            (
                                "Units",
                                "Raw EUR · triangle display EUR m · rates as fractions",
                            ),
                            (
                                "Loss-ratio basis",
                                "Selected loss ultimate / ultimate GWP",
                            ),
                        ),
                    ),
                    totals,
                    TextBlock(
                        "Assumptions & interpretation",
                        (
                            "Deterministic synthetic calendar histories with declared loss and premium ultimates, not fitted outputs. Calculate approves a loss-ultimate sensitivity; observed incurred, GWP and GEP remain unchanged.",
                            "Relative incurred divides by each cohort selected loss ultimate. Relative GWP and GEP each divide by their own declared premium ultimate, never the latest observation. The premium navigator shows the selected measure ultimate and both normalized histories; premium has no inferred uncertainty band.",
                            "Incurred tracker intervals are fixed ±8%, ±12% and ±16% demo spreads, not fitted probability coverage. The pooled observed reference changes cohort mix by age; absolute references use the fixed 2026 ultimate scale, not the navigator selection.",
                            "Actual versus expected compares the last observed quarterly incurred increment with the previous observed quarter carried forward per cohort. This synthetic carry-forward baseline is not a fitted reserving expectation; the delta is actual minus expected on the same EUR axis.",
                            "Triangles share the same observation calendar as the trackers. Display scaling to EUR m leaves raw amounts unchanged. Observed zero and negative corrections remain evidence; future quarters remain unknown, never zero.",
                        ),
                    ),
                ),
                description="Review snapshot context, declared assumptions and analytical bases.",
            ),
            Page(
                "triangle-data",
                "Triangle Data",
                (triangle_data,),
                description="Inspect raw loss and premium triangles in incremental or cumulative form.",
            ),
            Page(
                "triangle-analysis",
                "Triangle Analysis",
                (analysis,),
                description="Inspect observed adjacent-age incurred link ratios by underwriting year.",
            ),
            Page(
                "emergence",
                "Emergence Patterns",
                (emergence,),
                description="Compare underwriting-year emergence on loss and premium ultimate bases.",
            ),
            Page(
                "results",
                "Reserving Results",
                (results,),
                description="Review approved portfolio totals and UWY evidence; calculate only when assumptions are ready.",
            ),
            Page(
                "actual-vs-expected",
                "Actual vs Expected",
                (actual_expected,),
                description="Observed quarter versus previous-quarter carry-forward baseline.",
            ),
            Page(
                "tracker",
                "Incurred Tracker",
                (tracker,),
                description="Compare observed incurred development with selected ultimates and the pooled reference.",
            ),
            Page(
                "premium-tracker",
                "Premium Tracker",
                (premium,),
                description="Compare written and earned premium development with declared premium ultimates.",
            ),
        ),
        valuation=base.valuation,
        brand="reserving-studio",
        description="Actuarial analytics · synthetic reference",
    )


def build_calculation(*, calculate=calculate_sensitivity):
    """Bind an ordinary numerical function; initial evidence never invokes it."""
    return Calculation(
        "reference-sensitivity",
        "Synthetic ultimate sensitivity",
        inputs=(
            NumberInput(
                "ultimate_multiplier",
                "Selected ultimate multiplier",
                1.0,
                0.8,
                1.4,
            ),
        ),
        calculate=calculate,
        initial_context=calculate_sensitivity({"ultimate_multiplier": 1.0}),
        page_id="results",
        position="after",
        description="Synthetic sensitivity only. Edit the multiplier, then Calculate to approve loss ultimates for all analytical pages. Display choices do not run the calculation.",
    )


def create_demo_app(*, calculate=calculate_sensitivity):
    """Construct an independent app without starting a server or running calculate."""
    from dash_dashboard import create_app

    return create_app(
        build_dashboard(), calculation=build_calculation(calculate=calculate)
    )


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8050)
    args = parser.parse_args(argv)
    create_demo_app().run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()
