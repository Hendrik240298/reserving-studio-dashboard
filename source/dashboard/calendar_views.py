"""Engine-neutral presentation recipes shared by the Dash and Panel examples.

These describe the approved synthetic fixture; no numerical model is fitted.
"""

from itertools import pairwise, product

import plotly.graph_objects as go

from dashboard.blocks import (
    Control,
    DataTable,
    KeyValueList,
    Metric,
    MetricGrid,
    PlotlyFigure,
    TableColumn,
    TextBlock,
    TrackerFigureState,
    TrackerPanel,
    TrackerRow,
)


def prepare_analysis(data):
    history = data.histories["incurred"].cumulative
    ratios = [
        [b / a if a and b is not None else None for a, b in pairwise(row)]
        for row in history
    ]
    heatmap = go.Figure(
        go.Heatmap(
            x=data.development_months[1:],
            y=data.uwys,
            z=ratios,
            colorscale="Blues",
            colorbar={"title": "Link ratio"},
            hoverongaps=False,
            hovertemplate="UWY %{y}<br>%{x} months<br>Link ratio %{z:.3f}<extra></extra>",
        )
    )
    heatmap.update_layout(
        template="plotly_white",
        xaxis={
            "title": "Development ending · months",
            "tickvals": list(range(12, 121, 12)),
        },
        yaxis={"title": "UWY", "type": "category", "autorange": "reversed"},
    )
    emergence = go.Figure()
    for i, year in enumerate(data.uwys):
        emergence.add_trace(
            go.Scatter(
                x=data.development_months,
                y=_relative(data, "incurred", i),
                name=f"UWY {year}",
                mode="lines+markers",
                connectgaps=False,
            )
        )
    emergence.add_trace(
        go.Scatter(
            x=data.development_months,
            y=_pooled_reference(data, "incurred"),
            name="Pooled observed reference",
            mode="lines",
            connectgaps=False,
            line={"color": "#202a34", "dash": "dash", "width": 2},
        )
    )
    emergence.update_layout(
        template="plotly_white",
        xaxis={
            "title": "Development · months",
            "tickvals": list(range(12, 121, 12)),
            "range": [0, 123],
        },
        yaxis={
            "title": "Incurred / selected loss ultimate",
            "tickformat": ".0%",
            "rangemode": "tozero",
        },
    )
    return (
        PlotlyFigure("triangle-analysis", "Incurred link ratios", heatmap),
        PlotlyFigure("emergence-pattern", "Incurred emergence", emergence),
    )


def prepare_results(data):
    return [
        MetricGrid(
            [
                Metric("Incurred · EUR", data.incurred, "amount"),
                Metric("Selected ultimate · EUR", data.ultimate, "amount"),
                Metric("IBNR · EUR", data.ibnr, "amount"),
                Metric("Selected LR · ultimate GWP basis", data.loss_ratio, "percent"),
            ]
        ),
        DataTable(
            "reserving-results",
            "Reserving results · EUR",
            [
                TableColumn("uwy", "UWY"),
                TableColumn("incurred", "Incurred", "amount"),
                TableColumn("gwp", "GWP at cutoff", "amount"),
                TableColumn("ultimate_gwp", "Ultimate GWP", "amount"),
                TableColumn("ultimate", "Selected loss ultimate", "amount"),
                TableColumn("loss_ratio", "Selected LR", "percent"),
                TableColumn("ibnr", "IBNR", "amount"),
            ],
            data.rows,
        ),
    ]


def prepare_details(data):
    return [
        KeyValueList(
            "Snapshot context",
            [
                ("Segment", data.segment),
                ("Valuation", data.valuation),
                ("Data cutoff", data.data_cutoff),
                ("Underwriting years", f"{data.uwys[0]}–{data.uwys[-1]}"),
                ("Calendar", "Annual Jan-1 UWYs · quarterly ages 3–120 months"),
                ("Units", "Raw EUR; triangle display EUR m; rates are fractions"),
                ("Large-loss threshold", "EUR 1,000,000 inclusive"),
                ("Provenance", data.metadata["provenance"]),
            ],
        ),
        TextBlock(
            "Demo assumptions & interpretation",
            [
                "Deterministic synthetic calendar histories. GWP uses cohort writing schedules and endorsements; GEP uses causal earning lags. Loss histories use cohort-specific emergence speeds. Selected loss and premium ultimates are declared inputs, not fitted outputs. Future quarters remain unknown, never zero.",
                "Selected LR divides selected loss ultimate by ultimate GWP; GWP at cutoff is separately labelled. Relative loss curves divide by each cohort selected loss ultimate. Relative GWP/GEP curves divide by each cohort respective premium ultimate, never its latest observation.",
                "The pooled observed reference at each age is total known incurred (or premium) divided by the matching cohorts ultimate total. Its cohort mix changes by age; it is descriptive, not an expected/calibrated model. Age 120 has no observations and stays blank. Absolute reference views use the fixed 2026 selected ultimate scale, not the selected navigator year.",
                "Demo interval labels 80%, 90%, 95% select fixed ±8%, ±12%, ±16% multiplicative spreads around that pooled reference. These are not probability coverage, fitted predictive intervals, simulation or live recalculation. Premium has no inferred uncertainty band.",
                "Claims are a deterministic allocation fixture, not claim records: cohort-specific major allocations and bounded residual pieces reconcile exactly to each current incurred total. Classification is derived from each allocated amount: Large Loss at or above EUR 1m, otherwise Attritional. No fixed 70% large-loss assumption.",
                "Triangles retain raw EUR beneath EUR m display scaling; cumulative and incremental views share the same dates and mask. Link ratios use adjacent known cumulative incurred values; missing and zero denominators remain unavailable. The public incurred/paid sample is validation-only, supplies no premium/currency/claim assumptions, and is not relabelled into this synthetic calendar.",
            ],
        ),
    ]


def _relative(data, measure, index):
    base = data.rows[index][
        "ultimate" if measure == "incurred" else "ultimate_" + measure
    ]
    return tuple(
        None if v is None else v / base
        for v in data.histories[measure].cumulative[index]
    )


def _pooled_reference(data, measure):
    result = []
    for j in range(len(data.development_months)):
        known = [i for i in range(len(data.uwys)) if data.observed_mask[i][j]]
        denominator = sum(
            data.rows[i]["ultimate" if measure == "incurred" else "ultimate_" + measure]
            for i in known
        )
        result.append(
            sum(data.histories[measure].cumulative[i][j] for i in known) / denominator
            if denominator
            else None
        )
    return result


def prepare_tracker(data, *, premium=False):
    """Explicit ultimate denominators; complete calendar axes; no latest normalization."""
    measures = ("gwp", "gep") if premium else ("incurred",)
    controls = [Control("Underwriting Year", data.uwys, "2026", "uwy")]
    controls += (
        [Control("Premium Type", ["GWP", "GEP"], "GWP", "premium_type")]
        if premium
        else [Control("Demo interval", ["80%", "90%", "95%"], "90%", "alpha")]
    )
    controls += [Control("View", ["% Relative", "EUR Absolute"], "% Relative", "view")]
    keys = ("premium_type", "view") if premium else ("alpha", "view")
    states = []
    for choice, view in product(controls[1].options, controls[2].options):
        measure = choice.lower() if premium else "incurred"
        absolute = view == "EUR Absolute"
        figure = go.Figure()
        for i, year in enumerate(data.uwys):
            figure.add_trace(
                go.Scatter(
                    x=data.development_months,
                    y=data.histories[measure].cumulative[i]
                    if absolute
                    else _relative(data, measure, i),
                    name=f"UWY {year}",
                    mode="lines+markers",
                    connectgaps=False,
                    line={"color": "#526778", "width": 1},
                    marker={"size": 5},
                    showlegend=False,
                    hovertemplate="%{x} months<br>"
                    + ("%{y:,.0f} EUR" if absolute else "%{y:.1%} of ultimate")
                    + "<extra>%{fullData.name}</extra>",
                )
            )
        base = (
            data.rows[-1]["ultimate_" + measure]
            if premium
            else data.rows[-1]["ultimate"]
        )
        reference = [
            v * base if absolute and v is not None else v
            for v in _pooled_reference(data, measure)
        ]
        if not premium:
            spread = {"80%": 0.08, "90%": 0.12, "95%": 0.16}[choice]
            for upper in (False, True):
                figure.add_trace(
                    go.Scatter(
                        x=data.development_months,
                        y=[
                            None
                            if v is None
                            else v * (1 + spread if upper else 1 - spread)
                            for v in reference
                        ],
                        mode="lines",
                        line={"width": 0},
                        connectgaps=False,
                        fill="tonexty" if upper else None,
                        fillcolor="rgba(144,58,31,.16)",
                        name=f"{choice} fixed demo spread",
                        showlegend=upper,
                        hoverinfo="skip",
                    )
                )
        figure.add_trace(
            go.Scatter(
                x=data.development_months,
                y=reference,
                mode="lines",
                connectgaps=False,
                name="Pooled observed reference"
                + (" · 2026 ultimate scale" if absolute else ""),
                line={"color": "#713d84", "dash": "dash", "width": 2},
            )
        )
        figure.update_layout(
            legend={
                "orientation": "h",
                "x": 0,
                "y": 1.02,
                "yanchor": "bottom",
                "font": {"size": 10},
            },
            template="plotly_white",
            xaxis={
                "title": "Development · months",
                "tickvals": list(range(12, 121, 12)),
                "range": [0, 123],
            },
            yaxis={
                "title": f"Cumulative {measure.upper() if premium else 'incurred'} · EUR"
                if absolute
                else f"{measure.upper() if premium else 'Incurred'} / {'premium ultimate' if premium else 'selected loss ultimate'}",
                "tickformat": ",.0f" if absolute else ".0%",
                "rangemode": "tozero",
            },
        )
        states.append(
            TrackerFigureState(
                f"{keys[0]}={choice}|view={view}",
                figure,
                {year: i for i, year in enumerate(data.uwys)},
            )
        )
    rows = [
        TrackerRow(
            year,
            None if premium else row["loss_ratio"],
            row["gwp" if premium else "incurred"],
            _relative(data, measures[0], i),
            _relative(data, "gep", i) if premium else (),
            year == "2026",
        )
        for i, (year, row) in enumerate(zip(data.uwys, data.rows, strict=True))
    ]
    return TrackerPanel(
        "premium-development-tracker" if premium else "incurred-tracker",
        "Premium development" if premium else "Incurred development",
        list(reversed(rows)),
        controls,
        keys,
        states,
        "premium_type=GWP|view=% Relative" if premium else "alpha=90%|view=% Relative",
        show_ratio=not premium,
        primary_label="GWP · EUR" if premium else "Incurred · EUR",
        first_sparkline_label="GWP / ultimate" if premium else "Incurred / ultimate",
        second_sparkline_label="GEP / ultimate" if premium else None,
    )


def prepare_claim_tables(data):
    """A reconciled allocation fixture; classification follows amounts, not shares."""
    groups = {"Large Loss": [], "Attritional": []}
    for i, source in enumerate(data.rows):
        total = source["incurred"]
        major = round(total * (0.43 + 0.04 * (i % 5)))
        rest = total - major
        pieces = [major]
        while rest:
            amount = min(rest, 310_000 + 35_000 * ((i + len(pieces)) % 7))
            pieces.append(amount)
            rest -= amount
        for j, amount in enumerate(pieces, 1):
            kind = "Large Loss" if amount >= 1_000_000 else "Attritional"
            groups[kind].append(
                {
                    "claim_id": f"DEMO-{source['uwy']}-{j:02}",
                    "uwy": source["uwy"],
                    "incurred": amount,
                    "classification": kind,
                }
            )
    columns = [
        TableColumn("claim_id", "Claim ID"),
        TableColumn("uwy", "UWY"),
        TableColumn("incurred", "Incurred", "amount"),
        TableColumn("classification", "Classification"),
    ]
    return {
        (kind,): DataTable(
            "claims-" + kind.lower().replace(" ", "-"),
            f"{kind} Claims · EUR",
            columns,
            sorted(rows, key=lambda r: r["incurred"], reverse=True),
        )
        for kind, rows in groups.items()
    }


def prepare_triangle_tables(data):
    """Six views over the identical raw-EUR history and observation calendar."""
    columns = [
        TableColumn("uwy", "UWY"),
        *[TableColumn(str(m), str(m), "amount") for m in data.development_months],
    ]
    return {
        (measure, view): DataTable(
            f"{measure.lower()}-{view.lower()}",
            f"{view} {measure} · EUR m",
            columns,
            [
                dict(
                    uwy=year,
                    **{
                        str(m): value
                        for m, value in zip(
                            data.development_months, values, strict=True
                        )
                    },
                )
                for year, values in zip(
                    data.uwys,
                    getattr(data.histories[measure.lower()], view.lower()),
                    strict=True,
                )
            ],
        )
        for measure in ("Incurred", "GWP", "GEP")
        for view in ("Incremental", "Cumulative")
    }
