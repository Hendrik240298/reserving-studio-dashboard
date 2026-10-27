"""Triangle rendering preserves geometry, raw amounts and observed zeros."""

from dataclasses import replace

import panel as pn
import pytest
from dashboard.blocks import (
    Control,
    DashboardTab,
    DataTable,
    StaticDashboard,
    TableColumn,
)
from panel_dashboard.renderer import TableViews, render_dashboard, validate_dashboard


def triangle_definition(**kwargs):
    table = DataTable(
        "quarterly-incurred",
        "Cumulative Incurred",
        [
            TableColumn("uwy", "UWY"),
            *[TableColumn(str(m), str(m), "amount") for m in (3, 6, 9)],
        ],
        [
            {"uwy": "2025", "3": 0, "6": 1_250_000, "9": 1_500_000},
            {"uwy": "2026", "3": 250_000, "6": None, "9": None},
        ],
    )
    block = TableViews(
        "quarterly-triangle",
        "Triangle",
        [Control("View", ["Cumulative"], "Cumulative", "view")],
        {("Cumulative",): table},
        triangular=True,
        amount_scale=1_000_000,
        amount_unit="EUR m",
        **kwargs,
    )
    return StaticDashboard(
        "Test", "Segment", [DashboardTab("data", "Data", "Data", "", [block])]
    )


def test_triangular_view_preserves_order_raw_amounts_and_observed_zero():
    definition = triangle_definition()
    view = render_dashboard(definition)
    html = next(
        p.object
        for p in view.select(pn.pane.HTML)
        if "pd-development-table" in p.object
    )
    assert 'aria-label="Cumulative Incurred"' in html
    assert "Development · months" in html and "EUR m" in html
    assert "<button" not in html and "onclick" not in html
    assert html.index("2025") < html.index("2026")
    assert 'data-value="1250000"' in html and ">1.25<" in html
    assert 'data-value="0"' in html and ">0.00<" in html
    assert html.count('class="pd-future"') == 2
    assert 'aria-label="Unobserved"' in html
    assert (
        definition.tabs[0].blocks[0].tables[("Cumulative",)].rows[0]["6"] == 1_250_000
    )


@pytest.mark.parametrize("scale", [0, -1, float("nan"), float("inf"), True, "1000"])
def test_invalid_triangle_scale_fails_preflight_with_component(scale):
    definition = triangle_definition()
    page = definition.tabs[0]
    bad = replace(page.blocks[0], amount_scale=scale)
    with pytest.raises(ValueError, match="quarterly-triangle.*scale"):
        validate_dashboard(replace(definition, tabs=[replace(page, blocks=[bad])]))


@pytest.mark.parametrize("change", ["ages", "order", "gap", "unit", "flag"])
def test_invalid_triangle_geometry_fails_preflight(change):
    definition = triangle_definition()
    page = definition.tabs[0]
    block = page.blocks[0]
    table = block.tables[("Cumulative",)]
    if change == "ages":
        table = replace(table, columns=[table.columns[0], *reversed(table.columns[1:])])
    elif change == "order":
        table = replace(table, rows=list(reversed(table.rows)))
    elif change == "gap":
        table = replace(table, rows=[{**table.rows[0], "6": None}, table.rows[1]])
    elif change == "unit":
        block = replace(block, amount_unit=42)
    else:
        block = replace(block, triangular="yes")
    block = replace(block, tables={("Cumulative",): table})
    with pytest.raises(ValueError, match="quarterly-triangle"):
        validate_dashboard(replace(definition, tabs=[replace(page, blocks=[block])]))


def test_triangle_scaling_overflow_fails_before_rendering():
    definition = triangle_definition()
    page = definition.tabs[0]
    block = page.blocks[0]
    table = block.tables[("Cumulative",)]
    table = replace(table, rows=[{**table.rows[0], "6": 1e308}, table.rows[1]])
    block = replace(block, tables={("Cumulative",): table}, amount_scale=0.01)
    with pytest.raises(ValueError, match="quarterly-triangle.*scaled"):
        validate_dashboard(replace(definition, tabs=[replace(page, blocks=[block])]))
