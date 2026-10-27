"""Synthetic ultimate-sensitivity calculation example."""

from __future__ import annotations

import math
from dataclasses import replace

from dash_dashboard import (
    Calculation,
    Choice,
    Dashboard,
    NumberInput,
    Page,
    TextBlock,
    View,
    ViewResult,
)
from dashboard.calendar_data import prepare_calendar_data
from dashboard.calendar_views import prepare_details, prepare_results

from .workbench import tracker_view


def _ultimate_multiplier(assumptions):
    """Reject nonnumeric/nonfinite input rather than silently coercing it."""
    if set(assumptions) != {"ultimate_multiplier"}:
        raise ValueError("Expected exactly the ultimate_multiplier assumption")
    value = assumptions["ultimate_multiplier"]
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not 0.8 <= value <= 1.4
    ):
        raise ValueError("ultimate_multiplier must be a finite number from 0.8 to 1.4")
    return float(value)


def calculate_sensitivity(assumptions):
    """Multiply declared loss ultimates only; no fitting or backend invocation.

    The small JSON result is the approved session context, not a serialized
    model, plot or opaque server-side object handle. Observations stay fixed.
    """
    multiplier = _ultimate_multiplier(assumptions)
    rows = []
    for source in prepare_calendar_data().rows:
        row = dict(source)
        row["ultimate"] = source["ultimate"] * multiplier
        row["ibnr"] = row["ultimate"] - row["incurred"]
        row["loss_ratio"] = row["ultimate"] / row["ultimate_gwp"]
        row["incurred_completion"] = row["incurred"] / row["ultimate"]
        rows.append(row)
    return {
        "ultimate_multiplier": multiplier,
        "provenance": "Synthetic declared ultimate sensitivity; not a fitted model",
        "rows": rows,
    }


def build_calculation(*, calculate=calculate_sensitivity):
    """Inject an ordinary function; factory creation never invokes that function."""
    return Calculation(
        "studio-sensitivity",
        "Synthetic ultimate sensitivity",
        inputs=(
            NumberInput(
                "ultimate_multiplier", "Selected ultimate multiplier", 1.0, 0.8, 1.4
            ),
        ),
        calculate=calculate,
        initial_context=calculate_sensitivity({"ultimate_multiplier": 1.0}),
    )


def build_dashboard():
    """Consumer-owned providers read approved results; choices only format them."""
    base = prepare_calendar_data()

    def results(choices, context):
        data = replace(base, rows=tuple(dict(row) for row in context["rows"]))
        prepared = prepare_results(data)
        return ViewResult(
            blocks=(prepared[0 if choices["presentation"] == "Summary" else 1],)
        )

    results_view = View(
        "studio-results",
        "Selected results",
        results,
        controls=(
            Choice("presentation", "Evidence", ("Summary", "By UWY"), "Summary"),
        ),
    )

    def emergence(choices, context):
        data = replace(base, rows=tuple(dict(row) for row in context["rows"]))
        return tracker_view(data).provider(choices, context)

    emergence_view = replace(
        tracker_view(base),
        id="studio-emergence",
        title="Sensitivity emergence",
        provider=emergence,
    )
    details = (
        TextBlock(
            "Synthetic adapter demonstration",
            (
                "Selected synthetic loss ultimates are multiplied by a declared sensitivity; they are not fitted. Observed amounts, premiums and the calendar remain unchanged.",
                "Edit the multiplier, then press Calculate to publish approved results to both views. Display choices and UWY navigation only prepare evidence from the last successful result. The default result is the unchanged declared fixture. No fitting, persistence or finalization is implemented.",
            ),
        ),
        *prepare_details(base),
    )
    return Dashboard(
        "Ultimate sensitivity",
        base.segment,
        pages=(
            Page("results", "Results", (results_view, emergence_view)),
            Page("details", "Details", details),
        ),
        valuation=base.valuation,
    )


def create_demo_app(*, calculate=calculate_sensitivity):
    """Build an independent app with an ordinary injected calculation function."""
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
