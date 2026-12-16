"""Public authoring contract: predictable definitions before rendering."""

import importlib

import pytest


def test_control_values_are_stable_and_whitelisted():
    m = importlib.import_module("reserving_studio_dashboard.model")
    view = m.View(
        "loss",
        "Loss",
        lambda choices, context: m.ViewResult(),
        (m.Choice("mode", "View", ("relative", "absolute"), "relative"),),
    )
    assert m.validate_choices(view, {"mode": "absolute"}) == {"mode": "absolute"}
    for invalid in ({"mode": "other"}, {}, {"mode": "relative", "extra": "x"}):
        with pytest.raises(ValueError):
            m.validate_choices(view, invalid)


@pytest.mark.parametrize(
    ("value_format", "filter_mode", "error"),
    [("text", "other", "unknown table filter"), ("amount", "values", "requires a text column")],
)
def test_invalid_table_column_filter_fails_at_authoring(value_format, filter_mode, error):
    from reserving_studio_dashboard import TableColumn

    with pytest.raises(ValueError, match=error):
        TableColumn("category", "Category", value_format, filter=filter_mode)


@pytest.mark.parametrize(
    "failure", ["duplicate", "unsupported", "choices", "identifier", "grid"]
)
def test_invalid_definitions_fail_before_layout(failure):
    from reserving_studio_dashboard.blocks import Grid, TextBlock
    from reserving_studio_dashboard.model import (
        Choice,
        Dashboard,
        Page,
        View,
        ViewResult,
        validate_dashboard,
    )

    view = View("loss", "Loss", lambda c, s: ViewResult())
    blocks = {
        "duplicate": (view, view),
        "unsupported": (object(),),
        "choices": (
            View("view", "View", view.provider, (Choice("mode", "Mode", ("a",), "b"),)),
        ),
        "identifier": (View("bad.id", "View", view.provider),),
        "grid": (Grid((TextBlock("a", ()),), (50,)),),
    }[failure]
    with pytest.raises(ValueError, match="pages/overview"):
        validate_dashboard(
            Dashboard("Test", "Segment", (Page("overview", "Overview", blocks),))
        )


def test_calculation_validates_numeric_state_and_json_results():
    from reserving_studio_dashboard.model import (
        Calculation,
        NumberInput,
        validate_assumptions,
        validate_context,
    )

    calculation = Calculation(
        "calculate",
        "Assumptions",
        (NumberInput("factor", "Factor", 1, 0.5, 2),),
        lambda x: x,
        {},
    )
    assert validate_assumptions(calculation, {"factor": 1.2}) == {"factor": 1.2}
    for value in (None, True, "1.2", float("nan"), 3):
        with pytest.raises(ValueError):
            validate_assumptions(calculation, {"factor": value})
    for context in ({"v": float("inf")}, {"v": object()}, {1: "bad"}, []):
        with pytest.raises(ValueError):
            validate_context(context)
    assert validate_context({"result": [0, None, 1.5]}) == {"result": [0, None, 1.5]}


@pytest.mark.parametrize(
    "row,scale",
    [({"uwy": "2026", "3": float("inf")}, 1), ({"uwy": "2026", "3": 1e300}, 1e-300)],
)
def test_invalid_numeric_evidence_is_rejected_not_displayed_as_zero(row, scale):
    from reserving_studio_dashboard import DataTable, TableColumn, TableSurface
    from reserving_studio_dashboard.model import validate_evidence

    table = DataTable(
        "table",
        "Values",
        (TableColumn("uwy", "UWY"), TableColumn("3", "3", "amount")),
        (row,),
    )
    with pytest.raises(ValueError):
        validate_evidence(TableSurface(table, False, scale))
    if scale == 1:
        with pytest.raises(ValueError):
            validate_evidence(table)


def test_triangle_pandas_missing_cannot_hide_an_interior_gap():
    import pandas as pd

    from reserving_studio_dashboard import DataTable, TableColumn, TableSurface
    from reserving_studio_dashboard.model import validate_evidence

    table = DataTable(
        "triangle",
        "Triangle",
        (
            TableColumn("uwy", "UWY"),
            TableColumn("3", "3", "amount"),
            TableColumn("6", "6", "amount"),
        ),
        ({"uwy": "2026", "3": pd.NA, "6": 4},),
    )
    with pytest.raises(ValueError, match="trailing"):
        validate_evidence(TableSurface(table, True))
