"""Controls that opt a link-ratio triangle into an in-memory reserving workflow."""

from __future__ import annotations

import json
import math

from dash import Input, Output, State, dcc, html

from .aio import render_choice
from .blocks import DataTable, TableColumn
from .model import (
    Choice,
    LinkRatioDraft,
    TableSurface,
    View,
    ViewResult,
    validate_choices,
    validate_evidence,
)
from .rendering import (
    _card,
    _evidence_id,
    _record_rows,
    _records,
    format_value,
    is_missing,
)

MODE = Choice("mode", "Basis", ("Absolute", "Relative"), "Absolute", presentation="segmented")
METHODS = ("CL", "BF")


def id_for(block, part):
    return f"da-link-ratio-{block.id}--{part}"


def status(block, part):
    return html.Div(id=id_for(block, part), role="status", className="da-fit-status")


def fit_status_ids(block):
    parts = ["status", "results-status"]
    if block.controls is not None:
        parts.append("apriori-status")
    if block.separate_emergence:
        parts.append("emergence-status")
    return [id_for(block, part) for part in parts]


def initial_draft(block):
    return {
        "revision": 0, "drops": list(block.initial_drops),
        "choices": {c.key: c.default for c in block.controls.choices},
        "tail_fit_ages": list(block.controls.initial_tail_fit_ages),
        "attachment_age": block.controls.initial_attachment_age,
        "apriori": dict(block.controls.apriori),
    }


def parse_draft(block, draft, drops):
    controls = block.controls
    view = View(block.id, "Fit controls", lambda *_: ViewResult(), controls=controls.choices)
    choices = validate_choices(view, draft.get("choices"))
    ages = draft.get("tail_fit_ages")
    attachment = draft.get("attachment_age")
    apriori = draft.get("apriori")
    if (
        type(ages) is not list or any(type(age) is not str or age not in controls.tail_ages for age in ages)
        or len(ages) != len(set(ages)) or (attachment is not None and attachment not in controls.tail_ages)
    ):
        raise ValueError("Invalid tail ages")
    if type(apriori) is not dict or set(apriori) != set(controls.apriori) or any(
        type(value) not in (int, float) or not math.isfinite(value) or value < 0 for value in apriori.values()
    ):
        raise ValueError("Invalid a priori loss ratios")
    return LinkRatioDraft(drops, choices, tuple(ages), attachment, apriori)


def validate_controls(block):
    controls = block.controls
    if controls is None:
        return
    validate_evidence(View(block.id, "Fit controls", lambda *_: ViewResult(), controls=controls.choices))
    keys = [col.key for col in block.surface.table.columns[1:]]
    if any(not key.isdecimal() for key in keys) or list(map(int, keys)) != sorted(set(map(int, keys))):
        raise ValueError("Controlled link ratios require increasing development-age keys")
    allowed = set(keys)
    if not controls.tail_ages or len(set(controls.tail_ages)) != len(controls.tail_ages) or set(controls.tail_ages) - allowed:
        raise ValueError("Tail ages must be distinct development column keys")
    if not controls.apriori:
        raise ValueError("At least one a priori row is required")
    initial_ages = controls.initial_tail_fit_ages
    if not isinstance(initial_ages, (tuple, list)) or any(type(age) is not str for age in initial_ages):
        raise ValueError("Initial tail fit ages must be a sequence of age keys")
    parse_draft(block, initial_draft(block), tuple(block.initial_drops))
    validate_result_modes(block, block.initial)


def validate_result_modes(block, fit):
    relative = fit.relative_results
    initial = block.initial.relative_results
    if not isinstance(relative, DataTable) or not isinstance(initial, DataTable) or tuple(relative.columns) != tuple(initial.columns):
        raise ValueError("The relative Results columns must match the initial grid")
    validate_evidence(relative)
    columns = {c.key for c in (*fit.results.columns, *relative.columns)}
    years = set(block.controls.apriori)
    for table in (fit.results, relative):
        keys = [str(row.get("uwy")) for row in table.rows]
        if set(keys) != years or len(keys) != len(years) or "method" not in {c.key for c in table.columns}:
            raise ValueError("Results and a priori rows must each have one matching UWY")
        if any(row.get("method") not in METHODS for row in table.rows):
            raise ValueError("Unknown selected method")
    if set(fit.method_values) != years:
        raise ValueError("Missing per-year selection evidence")
    for methods in fit.method_values.values():
        if set(methods) != set(METHODS):
            raise ValueError("Both indications are required")
        for fields in methods.values():
            if set(fields) - (columns - {"uwy", "method"}):
                raise ValueError("Unknown selected-result column")
            for value in fields.values():
                format_value(value, "number")


def control_bar(block):
    return html.Div([
        render_choice(c, id_for(block, "choice-" + c.key)) for c in block.controls.choices
    ], className="da-controls da-fit-controls")


def initial_state(block):
    draft = initial_draft(block)
    return {
        "revision": 0, "draft": draft, "selection": {},
        "applied": {"revision": 0, "draft": draft, "evidence": result_packet(block.initial)},
    }


def client_config(block):
    initial = initial_draft(block)
    return json.dumps({
        "prefix": id_for(block, ""), "initial": initial,
        "state_id": id_for(block, "state"),
        "applied": {"revision": 0, "draft": initial, "evidence": result_packet(block.initial)},
        "status_ids": fit_status_ids(block),
        "choices": [c.key for c in block.controls.choices],
        "allowed": sorted(map(tuple, block.editable_cells), key=lambda cell: (cell[0], int(cell[1]))),
    })


def edit_button(kind, label, content, *, year=None, age=None, pressed=False):
    attrs = {"data-edit": kind, "aria-label": label, "aria-pressed": str(pressed).lower()}
    if year is not None:
        attrs["data-uwy"] = year
    if age is not None:
        attrs["data-age"] = age
    return html.Button(content, type="button", className="da-factor-button", title=label, **attrs)


def head_row(block, fit):
    return html.Tr([html.Th(col.label, scope="col") for col in (*block.surface.table.columns, *fit.projected_columns)])


def fitted_rows(block, fit, draft):
    cols = (*block.surface.table.columns[1:], *fit.projected_columns)
    permitted = set(block.controls.tail_ages)
    selected = set(draft.tail_fit_ages)
    bounds = sorted(map(int, selected))
    rows = []
    for label, values in fit.factors.items():
        cells = []
        for col, value in zip(cols, values, strict=True):
            text = "" if is_missing(value) else format_value(value, "number", decimals=5)
            if col.key in permitted and label == "LDF":
                text = edit_button("fit", f"Tail fit age {col.key} months", text or "—", age=col.key,
                                   pressed=col.key in selected)
            if col.key in permitted and label == "Tail":
                text = edit_button("attach", f"Attach tail at {col.key} months", text or "—", age=col.key,
                                   pressed=col.key == draft.attachment_age)
            in_range = label == "LDF" and bool(bounds) and bounds[0] <= int(col.key) <= bounds[-1]
            cells.append(html.Td(text, key=col.key, title="Unavailable" if is_missing(value) else str(value),
                                 **{"data-fit-range": str(in_range).lower()}))
        hint = {"LDF": "Select ages to bound the tail fit", "Tail": "Select the tail attachment age"}.get(label)
        rows.append(html.Tr([html.Th(label, scope="row", title=hint), *cells], key=label, **{"data-factor-row": label}))
    return rows


def _grid(table, grid_id, edit_field, editor, params):
    grid = _records(TableSurface(table), grid_id)
    grid.getRowId = "params.data.uwy"
    for column in grid.columnDefs:
        if column["field"] == edit_field:
            classes = ["da-editable-cell"]
            if column.get("type") == "numericColumn":
                classes.append("ag-right-aligned-cell")
            column.update(editable=True, cellEditor=editor, cellClass=classes,
                          cellEditorParams=params, headerTooltip="Double-click a cell or press Enter to edit")
    return grid


def render_apriori(block):
    table = DataTable("apriori", "Expected loss ratio", (
        TableColumn("uwy", "UWY"), TableColumn("apriori", "Expected loss ratio (%)", "number"),
    ), [{"uwy": year, "apriori": value * 100} for year, value in block.controls.apriori.items()])
    grid = _grid(table, id_for(block, "apriori-grid"), "apriori", "agNumberCellEditor", {"min": 0})
    grid.columnDefs[0]["maxWidth"] = 112
    return _card("", [status(block, "apriori-status"), grid], class_name="da-table-card")


def _result_grid(block, table):
    grid = _grid(table, _evidence_id(block.id, "table", block.initial.results.id),
                 "method", "agSelectCellEditor", {"values": list(METHODS)})
    grid.dashGridOptions["headerHeight"] = 44
    for column in grid.columnDefs:
        column["wrapHeaderText"] = True
        column["minWidth"] = max(column["minWidth"], 105)
    return grid


def render_linked_results(block):
    return html.Div([
        html.Div([render_choice(MODE, id_for(block, "results-mode"))], className="da-controls da-fit-controls"),
        status(block, "results-status"),
        _card("", [_result_grid(block, block.initial.results)], class_name="da-table-card"),
    ])


def result_columns(block):
    return {"Absolute": _result_grid(block, block.initial.results).columnDefs,
            "Relative": _result_grid(block, block.initial.relative_results).columnDefs}


def result_packet(fit):
    return {"Absolute": _record_rows(fit.results), "Relative": _record_rows(fit.relative_results),
            "methods": fit.method_values}


def presentation_stores(block):
    return [dcc.Store(id=id_for(block, "approved"), data=result_packet(block.initial)),
            dcc.Store(id=id_for(block, "presentation"), data={})]


def register_control_callbacks(app, block, grid_id):
    def element(part):
        return id_for(block, part)

    root = json.dumps(element("editor"))
    app.clientside_callback(
        f"function(...values) {{ return window.daLinkRatio.controls({root}, values); }}",
        Output(element("control-signal"), "data"),
        *(Input(element("choice-" + c.key), "value") for c in block.controls.choices),
        Input(element("apriori-grid"), "cellValueChanged"), prevent_initial_call=True,
    )
    app.clientside_callback(
        f"function(events, selection) {{ return window.daLinkRatio.methods({root}, events, selection); }}",
        Output(element("presentation"), "data"), Input(grid_id, "cellValueChanged"),
        # The same property is State, not Input, so an edit cannot trigger itself.
        State(element("presentation"), "data"), prevent_initial_call=True,
    )
    app.clientside_callback(
        f"function(snapshot, selected, mode, columns) {{ return window.daLinkRatio.results(snapshot, selected, mode, columns, {json.dumps(result_columns(block))}); }}",
        Output(grid_id, "rowData"), Output(grid_id, "columnDefs"),
        Input(element("approved"), "data"), Input(element("presentation"), "data"),
        Input(element("results-mode"), "value"), State(grid_id, "columnDefs"),
        prevent_initial_call=True,
    )
