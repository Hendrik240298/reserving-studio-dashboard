"""Declared synthetic assumptions for the reference dashboard, not a fitted model."""

import math

from .calendar_data import prepare_calendar_data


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
