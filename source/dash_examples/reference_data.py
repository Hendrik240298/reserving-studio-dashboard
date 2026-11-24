"""Ordinary preparation of approved synthetic results, independent of UI events.

Histories and their calendar are read-only. Approved result rows replace only
selected assumptions/results; display preparation never executes a calculation.
"""

from dataclasses import replace

from dashboard.calendar_data import prepare_calendar_data


def prepare_data(context, *, base=None):
    """Copy approved browser-visible rows onto the unchanged observation fixture."""
    base = prepare_calendar_data() if base is None else base
    return replace(base, rows=tuple(dict(row) for row in context["rows"]))


def prepare_triangle_data(choices, context, *, base=None):
    """Select one raw-EUR triangle without changing its observation calendar."""
    from dashboard.calendar_views import prepare_triangle_tables

    return prepare_triangle_tables(prepare_data(context, base=base))[
        (choices["measure"], choices["view"])
    ]


def prepare_link_ratio_data(choices, context, *, base=None):
    """Adjacent known cumulative values; zero denominators remain unavailable."""
    from dashboard.blocks import DataTable, TableColumn

    data = prepare_data(context, base=base)
    measure = choices["measure"]
    columns = (
        TableColumn("uwy", "UWY"),
        *(TableColumn(str(m), str(m), "number") for m in data.development_months[1:]),
    )
    rows = []
    for year, values in zip(data.uwys, data.histories[measure.lower()].cumulative, strict=True):
        factors = {
            str(age): right / left if left and right is not None else None
            for age, left, right in zip(
                data.development_months[1:], values[:-1], values[1:], strict=True
            )
        }
        rows.append({"uwy": year, **factors})
    return DataTable(
        f"{measure.lower()}-link-ratios",
        f"{measure} link ratios",
        columns,
        tuple(rows),
    )


def prepare_actual_vs_expected(choices, context, *, base=None):
    """Last observed quarter versus a previous-quarter carry-forward baseline.

    This is a synthetic comparison, not a fitted expectation. The observation
    mask selects each cohort's two latest quarterly increments; loss-ultimate
    sensitivity changes neither actuals nor the baseline.
    """
    data = prepare_data(context, base=base)
    rows = []
    for year, mask, increments in zip(
        data.uwys,
        data.observed_mask,
        data.histories["incurred"].incremental,
        strict=True,
    ):
        observed = [j for j, known in enumerate(mask) if known]
        if len(observed) < 2:
            raise ValueError(
                f"UWY {year}: carry-forward comparison needs two observed quarters"
            )
        expected, actual = (increments[j] for j in observed[-2:])
        rows.append(
            {
                "uwy": year,
                "expected": expected,
                "actual": actual,
                "delta": actual - expected,
            }
        )
    totals = {
        key + "_total": sum(row[key] for row in rows)
        for key in ("expected", "actual", "delta")
    }
    return {
        "rows": tuple(rows),
        **totals,
        "delta_ratio": totals["delta_total"] / totals["expected_total"]
        if totals["expected_total"]
        else None,
    }


def prepare_incurred_tracker(choices, context, *, base=None):
    """Supply every cohort; the framework alone owns UWY selection and plotting.

    The borrowed pooled reference uses the same observed cohorts at each age.
    References and declared spreads are relative-only. Absolute mode shows
    cohort amounts without a scaled relative reference or interval.
    """
    from dash_dashboard import TrackerData, TrackerSeries
    from dashboard.calendar_views import _pooled_reference, _relative

    data = prepare_data(context, base=base)
    absolute = choices["view"] == "EUR Absolute"
    reference = (
        tuple(_pooled_reference(data, "incurred")) if not absolute else ()
    )
    spread = {"±8%": 0.08, "±12%": 0.12, "±16%": 0.16}[choices["alpha"]]
    return TrackerData(
        ages=data.development_months,
        x_label="Development · months",
        series=tuple(
            TrackerSeries(
                uwy=year,
                values=data.histories["incurred"].cumulative[i]
                if absolute
                else _relative(data, "incurred", i),
                primary_value=row["incurred"],
                ratio=row["ultimate"] / row["ultimate_gwp"],
                development=_relative(data, "incurred", i),
            )
            for i, (year, row) in enumerate(zip(data.uwys, data.rows, strict=True))
        ),
        y_label="Cumulative incurred · EUR"
        if absolute
        else "Incurred / selected loss ultimate",
        y_format=",.0f" if absolute else ".0%",
        reference=reference,
        reference_label="Pooled observed reference",
        lower=tuple(
            None if value is None else value * (1 - spread) for value in reference
        ),
        upper=tuple(
            None if value is None else value * (1 + spread) for value in reference
        ),
        band_label=f"Reference spread · {choices['alpha']}",
    )


def prepare_premium_tracker(choices, context, *, base=None):
    """Premium curves with selected ultimate amounts and separate GWP/GEP histories.

    Both mini-histories use their own declared premium ultimate. No uncertainty
    is inferred from the observed premium calendar.
    """
    from dashboard.calendar_views import _relative

    data = prepare_data(context, base=base)
    prepared = prepare_emergence_data(choices, context, base=data)
    measure = choices["measure"].lower()
    return replace(
        prepared,
        reference=() if choices["view"] == "EUR Absolute" else prepared.reference,
        series=tuple(
            replace(
                series,
                primary_value=row["ultimate_" + measure],
                development=_relative(data, "gwp", i),
                secondary_development=_relative(data, "gep", i),
            )
            for i, (series, row) in enumerate(
                zip(prepared.series, data.rows, strict=True)
            )
        ),
    )


def prepare_emergence_data(choices, context, *, base=None):
    """Observed cumulative incurred/GWP/GEP with explicitly chosen units/basis."""
    from dash_dashboard import TrackerData, TrackerSeries
    from dashboard.calendar_views import _pooled_reference, _relative

    data = prepare_data(context, base=base)
    measure = choices["measure"].lower()
    absolute = choices["view"] == "EUR Absolute"
    label = "Incurred" if measure == "incurred" else measure.upper()
    denominator = "ultimate" if measure == "incurred" else "ultimate_" + measure
    scale = data.rows[-1][denominator] if absolute else 1
    return TrackerData(
        ages=data.development_months,
        x_label="Development · months",
        series=tuple(
            TrackerSeries(
                uwy=year,
                values=data.histories[measure].cumulative[i]
                if absolute
                else _relative(data, measure, i),
                primary_value=row[measure],
                development=_relative(data, measure, i),
            )
            for i, (year, row) in enumerate(zip(data.uwys, data.rows, strict=True))
        ),
        y_label=f"Cumulative {'incurred' if measure == 'incurred' else label} · EUR"
        if absolute
        else f"{label} / {'selected loss ultimate' if measure == 'incurred' else 'premium ultimate'}",
        y_format=",.0f" if absolute else ".0%",
        reference=tuple(
            None if value is None else value * scale
            for value in _pooled_reference(data, measure)
        ),
        reference_label="Pooled observed reference"
        + (" · 2026 ultimate scale" if absolute else ""),
    )
