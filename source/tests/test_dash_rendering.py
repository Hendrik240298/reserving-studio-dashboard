"""Analytical meaning survives renderer changes, including real zero and gaps."""

import importlib
from decimal import Decimal

import pandas as pd


def flatten(component):
    yield component
    children = getattr(component, "children", None)
    for child in children if isinstance(children, (list, tuple)) else [children]:
        if hasattr(child, "to_plotly_json"):
            yield from flatten(child)


def test_triangle_preserves_raw_values_zero_future_and_scaling():
    r = importlib.import_module("reserving_studio_dashboard.rendering")
    from reserving_studio_dashboard import DataTable, TableColumn, TableSurface

    table = DataTable(
        "triangle",
        "Triangle · EUR m",
        (
            TableColumn("uwy", "UWY"),
            TableColumn("3", "3", "amount"),
            TableColumn("6", "6", "amount"),
        ),
        (
            {"uwy": "2025", "3": 2_500_000, "6": 3_000_000},
            {"uwy": "2026", "3": 0, "6": None},
        ),
    )
    component = r.render_block(TableSurface(table, True, 1_000_000, "EUR m"))
    cells = [
        c.to_plotly_json()["props"]
        for c in flatten(component)
        if type(c).__name__ == "Td"
    ]
    assert any(
        c.get("data-value") == "2500000" and c["children"] == "2.50" for c in cells
    )
    assert any(c.get("data-value") == "0" and c["children"] == "0.00" for c in cells)
    assert any(c.get("className") == "da-future" and c["children"] == "" for c in cells)
    assert not any(type(c).__name__ == "AgGrid" for c in flatten(component))
    assert r.format_value(pd.NA, "amount") == "—"
    assert r.format_value(float("nan"), "number") == "—"
    assert r.format_value(Decimal("0.1234"), "percent") == "12.3%"


def test_provider_cannot_create_nested_interactive_lifecycles():
    import pytest

    from reserving_studio_dashboard import Grid, View, ViewResult
    from reserving_studio_dashboard.rendering import render_result

    inner = View("inner", "Inner", lambda c, s: ViewResult())
    outer = View("outer", "Outer", lambda c, s: ViewResult())
    with pytest.raises(ValueError, match="static evidence"):
        render_result(ViewResult((Grid((inner,), (100,)),)), outer, {})


def test_tracker_styling_is_local_and_requires_a_valid_mapping():
    import plotly.graph_objects as go
    import pytest

    from reserving_studio_dashboard.rendering import styled_figure

    source = go.Figure(go.Scatter(x=[3, 6], y=[0, None], name="UWY 2026"))
    before = source.to_json()
    result = styled_figure(
        source, "tracker", selected="2026", trace_indices={"2026": 0}
    )
    assert result.data[0].line.color == "#16835b"
    assert source.to_json() == before
    with pytest.raises(ValueError):
        styled_figure(source, "tracker", selected="2026", trace_indices={"2026": 10})


def test_sparkline_fills_its_frame_without_joining_missing_quarters():
    from urllib.parse import unquote

    from reserving_studio_dashboard.rendering import _sparkline

    svg = unquote(_sparkline((0, 0.3, None, 0.6, 0.8), "Observed development").src)
    assert 'preserveAspectRatio="none"' in svg
    assert svg.count("<polyline") == 2


def test_authored_descriptions_and_grid_alignment_are_not_silently_dropped():
    from reserving_studio_dashboard import (
        DataTable,
        Grid,
        TableColumn,
        TableSurface,
        TextBlock,
    )
    from reserving_studio_dashboard.rendering import render_block

    table = DataTable(
        "values",
        "Values",
        (TableColumn("value", "Value", "amount"),),
        ({"value": 0},),
        description="Authored interpretation",
    )
    result = render_block(table)
    assert any(
        getattr(c, "children", None) == "Authored interpretation"
        for c in flatten(result)
    )
    scaled = render_block(
        TableSurface(table, amount_scale=1_000_000, amount_unit="EUR m")
    )
    assert any(getattr(c, "children", None) == "EUR m" for c in flatten(scaled))
    grid = render_block(
        Grid(
            (TextBlock("A", ("A",)), TextBlock("B", ("B",))),
            (60, 40),
            equal_height=False,
        )
    )
    assert grid.style["alignItems"] == "start"
