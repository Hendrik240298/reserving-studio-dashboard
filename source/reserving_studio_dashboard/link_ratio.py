"""Native link-ratio interaction. Consumer code owns the fit and its assumptions."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping

from dash import ALL, Input, Output, State, dcc, html

from . import link_ratio_controls as workflow
from .blocks import DataTable, PlotlyFigure
from .model import LinkRatioFit, TableSurface, validate_evidence
from .rendering import (
    _card,
    _evidence_figure,
    _evidence_id,
    _record_rows,
    _triangle,
    format_value,
    is_missing,
    render_block,
)

logger = logging.getLogger(__name__)


def _validate_drops(drops, allowed):
    if not isinstance(drops, (tuple, list)) or len(drops) > len(allowed):
        raise ValueError("Invalid factor exclusions")
    cells = []
    for cell in drops:
        if (
            not isinstance(cell, (tuple, list))
            or len(cell) != 2
            or any(type(part) is not str for part in cell)
            or tuple(cell) not in allowed
        ):
            raise ValueError("Exclusions must name editable observed numeric triangle cells")
        cells.append(tuple(cell))
    if len(set(cells)) != len(cells):
        raise ValueError("Duplicate factor exclusions")
    return tuple(cells)


def _validate_fit(block, fit):
    if not isinstance(fit, LinkRatioFit) or not isinstance(fit.factors, Mapping) or not fit.factors:
        raise ValueError("Expected a LinkRatioFit with fitted factor rows")
    if (
        not isinstance(fit.emergence, PlotlyFigure)
        or not isinstance(fit.results, DataTable)
        or fit.emergence.id != block.initial.emergence.id
        or fit.results.id != block.initial.results.id
        or tuple(fit.results.columns) != tuple(block.initial.results.columns)
        or tuple(fit.factors) != tuple(block.initial.factors)
    ):
        raise ValueError("The fitted evidence schema cannot change between exclusions")
    keys = [col.key for col in (*block.surface.table.columns[1:], *fit.projected_columns)]
    if fit.projected_columns and (block.controls is None or list(map(int, keys)) != sorted(set(map(int, keys)))):
        raise ValueError("Projected columns must follow the observed development ages")
    width = len(keys)
    for label, values in fit.factors.items():
        if type(label) is not str or not label or len(values) != width:
            raise ValueError("Fitted rows must be labelled and align with the triangle ages")
        for value in values:
            format_value(value, "number", decimals=5)
    format_value(fit.tail_multiplier, "number", decimals=5)


def validate_editor(block, path, seen):
    if not isinstance(block.surface, TableSurface) or not block.surface.triangular or not callable(block.fit):
        raise ValueError(f"{path}: LinkRatioTriangle needs a triangle surface and a fit function")
    if block.surface.cell_details:
        raise ValueError(f"{path}: cell_details is only supported on read-only triangles")
    validate_evidence(block.surface, path, seen)
    cohort, *ages = block.surface.table.columns
    if not ages or any(col.value_format != "number" for col in ages):
        raise ValueError(f"{path}: link-ratio ages must be numeric factor columns")
    observed = {
        (str(row[cohort.key]), col.key)
        for row in block.surface.table.rows
        for col in ages
        if not is_missing(row.get(col.key))
    }
    allowed = _validate_drops(block.editable_cells, observed)
    _validate_drops(block.initial_drops, set(allowed))
    _validate_fit(block, block.initial)
    validate_evidence(block.initial.emergence, path, seen)
    validate_evidence(block.initial.results, path)
    workflow.validate_controls(block)


def _id(block, part):
    return f"da-link-ratio-{block.id}--{part}"


def _button_id(block, cell):
    return {"component": "LinkRatioTriangle", "editor": block.id, "year": cell[0], "age": cell[1]}


def _factor_rows(fit):
    return [
        html.Tr([
            html.Th(label, scope="row"),
            *(html.Td("" if is_missing(value) else format_value(value, "number", decimals=5),
                       title="Unobserved" if is_missing(value) else str(value)) for value in values),
        ], **{"data-factor-row": label})
        for label, values in fit.factors.items()
    ]


def _tail_label(fit):
    value = fit.tail_multiplier
    if is_missing(value):
        return "Tail unavailable"
    return f"Tail × {format_value(value, 'number', decimals=5)}"


def render_editor(block):
    allowed = {tuple(cell) for cell in block.editable_cells}
    excluded = {tuple(cell) for cell in block.initial_drops}

    def cell_content(cell, age_label, text):
        if cell not in allowed:
            return text
        year, age = cell
        label = f"Exclude UWY {year}, development {age_label}, factor {text}"
        if block.controls is not None:
            return workflow.edit_button("drop", label, text, year=year, age=age, pressed=cell in excluded)
        return html.Button(
            text, id=_button_id(block, cell), n_clicks=0, type="button",
            className="da-factor-button", title=label,
            **{"aria-label": label, "aria-pressed": "true" if cell in excluded else "false",
               "data-uwy": year, "data-age": age},
        )

    surface = block.surface
    attrs, extra = {}, []
    if block.controls is None:
        initial = {"revision": 0, "drops": list(block.initial_drops)}
        table = _triangle(surface, show_caption=False, cell_content=cell_content,
                          footer=html.Tfoot(_factor_rows(block.initial), id=_id(block, "factors"),
                                            className="da-fitted-factors"))
    else:
        initial = workflow.initial_draft(block)
        edit_years = {year for year, _ in allowed}
        initial_model = workflow.parse_draft(block, initial, tuple(block.initial_drops))

        def row_header(year):
            if year not in edit_years:
                return year
            pressed = all(cell in excluded for cell in allowed if cell[0] == year)
            return workflow.edit_button("row", f"Exclude UWY {year}", year, year=year, pressed=pressed)

        attrs = {"id": _id(block, "editor"), "data-link-ratio": workflow.client_config(block)}
        extra = [
            dcc.Store(id=_id(block, "state"), data=workflow.initial_state(block)),
            dcc.Store(id=_id(block, "control-signal")), *workflow.presentation_stores(block),
            workflow.control_bar(block),
        ]
        table = _triangle(
            surface, show_caption=False, cell_content=cell_content, row_header=row_header,
            header=html.Thead(workflow.head_row(block, block.initial), id=_id(block, "head")),
            footer=html.Tfoot(workflow.fitted_rows(block, block.initial, initial_model), id=_id(block, "factors"),
                             className="da-fitted-factors"),
        )
    return html.Div([
        dcc.Store(id=_id(block, "draft"), data=initial),
        dcc.Store(id=_id(block, "response")),
        *extra,
        _card("", [
            html.Header([
                html.H2(surface.table.title),
                html.Strong(_tail_label(block.initial), id=_id(block, "tail"), title="Fitted tail multiplier"),
            ], className="da-triangle-heading"),
            html.P(surface.table.description, className="da-block-description") if surface.table.description else None,
            table,
            html.Div(id=_id(block, "status"), role="status", className="da-fit-status da-triangle-fit-error"),
        ], class_name="da-table-card"),
        *([] if block.separate_emergence else [render_block(block.initial.emergence, block.id)]),
    ], className="da-view-body", **attrs)


def render_results(block):
    if block.controls is not None:
        return workflow.render_linked_results(block)
    return html.Div([
        html.Div(id=_id(block, "results-status"), role="status", className="da-fit-status"),
        render_block(block.initial.results, block.id, show_title=False),
    ])


def render_emergence(block):
    return html.Div([
        workflow.status(block, "emergence-status"),
        render_block(block.initial.emergence, block.id, show_title=False),
    ])


def register_link_ratio_callbacks(app, block):
    draft_id = _id(block, "draft")
    response_id = _id(block, "response")
    status_ids = workflow.fit_status_ids(block)
    plot_id = _evidence_id(block.id, "plot", block.initial.emergence.id)
    grid_id = _evidence_id(block.id, "table", block.initial.results.id)
    allowed = {tuple(cell) for cell in block.editable_cells}

    @app.callback(Output(response_id, "data"), Input(draft_id, "data"), prevent_initial_call=True)
    def refit(draft):
        revision = draft.get("revision") if isinstance(draft, dict) else None
        if type(revision) is not int or revision < 1:
            return {"error": "Invalid fit request."}
        try:
            drops = _validate_drops(draft.get("drops"), allowed)
            fit_draft = workflow.parse_draft(block, draft, drops) if block.controls is not None else None
            fit = block.fit(drops if fit_draft is None else fit_draft)
            _validate_fit(block, fit)
            validate_evidence(fit.results)
            packet = {"revision": revision, "tail": _tail_label(fit), "figure": _evidence_figure(fit.emergence, plot_id)}
            if fit_draft is None:
                return {**packet, "factors": _factor_rows(fit), "rows": _record_rows(fit.results)}
            workflow.validate_result_modes(block, fit)
            return {**packet, "factors": workflow.fitted_rows(block, fit, fit_draft),
                    "head": workflow.head_row(block, fit), "results": workflow.result_packet(fit)}
        except Exception:
            logger.exception("Link-ratio fit failed for %s", block.id)
            return {"revision": revision, "error": "Fit failed — previous fit shown."}

    if block.controls is not None:
        _register_workflow_apply(app, block, response_id, plot_id, status_ids)
        workflow.register_control_callbacks(app, block, grid_id)
        return

    cell_pattern = _button_id(block, (ALL, ALL))
    app.clientside_callback(
        f"""function(clicks, cells, pressed, draft) {{
            const {{no_update, set_props}} = window.dash_clientside;
            // Dash can deliver several button changes in one callback.
            const revision = clicks.reduce((total, n) => total + n, 0);
            if (revision <= draft.revision) return no_update;
            const initial = new Set({json.dumps(block.initial_drops)}.map(cell => JSON.stringify(cell)));
            const drops = [];
            cells.forEach((id, i) => {{
                const cell = [id.year, id.age];
                const excluded = initial.has(JSON.stringify(cell)) !== (clicks[i] % 2 === 1);
                if (excluded) drops.push(cell);
                if (pressed[i] !== String(excluded)) set_props(id, {{"aria-pressed": String(excluded)}});
            }});
            const pending = {{children: "Fitting — previous fit shown."}};
            set_props({json.dumps(status_ids[0])}, {{children: ''}});
            for (const id of {json.dumps(status_ids[1:])}) set_props(id, pending);
            return {{revision, drops}};
        }}""",
        Output(draft_id, "data"), Input(cell_pattern, "n_clicks"),
        State(cell_pattern, "id"), State(cell_pattern, "aria-pressed"),
        State(draft_id, "data"), prevent_initial_call=True,
    )
    app.clientside_callback(
        f"""function(result, draft) {{
            const n = window.dash_clientside.no_update;
            if (!result || result.revision !== draft.revision) return Array({4 + len(status_ids)}).fill(n);
            const statuses = Array({len(status_ids)}).fill(result.error || '');
            if (result.error) return [n, n, n, n, ...statuses];
            return [result.factors, result.tail, result.figure, result.rows, ...statuses];
        }}""",
        Output(_id(block, "factors"), "children"), Output(_id(block, "tail"), "children"),
        Output(plot_id, "figure"), Output(grid_id, "rowData"),
        *(Output(id_, "children") for id_ in status_ids),
        Input(response_id, "data"), State(draft_id, "data"), prevent_initial_call=True,
    )


def _register_workflow_apply(app, block, response_id, plot_id, status_ids):
    root = json.dumps(_id(block, "editor"))
    app.clientside_callback(
        f"""function(result) {{
            const n = window.dash_clientside.no_update;
            if (!result || result.revision !== window.daLinkRatio.revision({root})) return Array({5 + len(status_ids)}).fill(n);
            const statuses = Array({len(status_ids)}).fill(result.error || '');
            if (result.error) return [n, n, n, n, n, ...statuses];
            window.daLinkRatio.applied({root}, result);
            return [result.factors, result.head, result.tail, result.figure, result.results, ...statuses];
        }}""",
        Output(_id(block, "factors"), "children"), Output(_id(block, "head"), "children"),
        Output(_id(block, "tail"), "children"), Output(plot_id, "figure"), Output(_id(block, "approved"), "data"),
        *(Output(id_, "children") for id_ in status_ids),
        Input(response_id, "data"), prevent_initial_call=True,
    )
