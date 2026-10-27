"""Prepared table choices are reusable analytical components, not inert controls."""

from __future__ import annotations

from dataclasses import replace
from itertools import product

import panel as pn
import pytest
from dashboard.blocks import (
    Control,
    DashboardTab,
    DataTable,
    StaticDashboard,
    TableColumn,
)
from panel_dashboard import renderer


def sample_views():
    assert hasattr(renderer, "TableViews"), (
        "A bounded reusable table-view component is needed"
    )
    controls = [
        Control("Type", ["Incurred", "GWP"], "Incurred", "data_type"),
        Control("View", ["Incremental", "Cumulative"], "Incremental", "triangle_view"),
    ]
    tables = {
        values: DataTable(
            f"table-{index}",
            " · ".join(values),
            [TableColumn("amount", "Amount", "amount")],
            [{"amount": (index + 1) * 100}],
        )
        for index, values in enumerate(product(*(c.options for c in controls)))
    }
    return renderer.TableViews("prepared-views", "Prepared triangle", controls, tables)


def definition(block):
    return StaticDashboard(
        "Prepared snapshot",
        "Synthetic",
        [DashboardTab("evidence", "Evidence", "Evidence", "", [block])],
    )


def test_prepared_table_controls_select_real_values_without_mutating_inputs():
    block = sample_views()
    view = renderer.render_dashboard(definition(block))
    controls = {widget.label: widget for widget in view.select(pn.widgets.Select)}

    def table_html():
        return next(p.object for p in view.select(pn.pane.HTML) if "<table" in p.object)

    assert 'data-value="100"' in table_html()
    controls["Type"].value = "GWP"
    assert 'data-value="300"' in table_html()
    controls["View"].value = "Cumulative"
    assert 'data-value="400"' in table_html()
    assert block.tables[("Incurred", "Incremental")].rows[0]["amount"] == 100


@pytest.mark.parametrize(
    "case", ["missing-state", "invalid-key", "bad-selection", "wrong-kind"]
)
def test_invalid_prepared_table_contract_fails_before_models_initialize(case):
    block = sample_views()
    if case == "missing-state":
        block = replace(
            block,
            tables={("Incurred", "Incremental"): next(iter(block.tables.values()))},
        )
    elif case == "invalid-key":
        block = replace(
            block,
            controls=[replace(block.controls[0], key="bad key"), block.controls[1]],
        )
    elif case == "bad-selection":
        block = replace(
            block,
            controls=[
                replace(block.controls[0], selected="Unknown"),
                block.controls[1],
            ],
        )
    else:
        block = replace(block, tables={key: "not a table" for key in block.tables})
    with pytest.raises((ValueError, TypeError), match="prepared-views"):
        renderer.render_dashboard(definition(block))
