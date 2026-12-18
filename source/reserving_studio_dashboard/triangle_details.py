"""On-demand input evidence for a prepared, read-only triangle."""

import logging
from uuid import uuid4

from dash import html
from flask import jsonify, request
from itsdangerous import BadSignature

from .model import TableSurface, ViewResult, validate_evidence, walk_blocks
from .rendering import format_value

logger = logging.getLogger(__name__)
_ROUTE = "_rsd-triangle-detail"
_SALT = "rsd-triangle-detail"


def register_triangle_details(app, static_triangles, views, signer):
    """Keep the detail tables on the server; mount only a source reference."""
    url = app.config.requests_pathname_prefix + _ROUTE

    @app.server.route(app.config.routes_pathname_prefix + _ROUTE, methods=["POST"])
    def triangle_detail():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return "", 400
        reference, cell = data.get("source"), data.get("cell")
        if type(reference) is not str or (
            type(cell) is not list or len(cell) != 2 or any(type(key) is not str for key in cell)
        ):
            return "", 400
        try:
            source = signer.loads(reference, salt=_SALT)
        except BadSignature:
            return "", 400
        try:
            triangle = resolve(source)
            detail = (triangle.cell_details or {}).get(tuple(cell)) if triangle else None
            if detail is None:
                return "", 404
            validate_evidence(detail, f"triangle/{source['table']}/cell_details/{tuple(cell)!r}")
            response = jsonify(_table_data(detail))
        except Exception:
            logger.exception("Unable to load triangle cell detail")
            return "", 500
        response.headers["Cache-Control"] = "no-store"
        return response

    def resolve(source):
        table_id = source["table"]
        if "view" not in source:
            return static_triangles.get(table_id)
        # Replay against the mounted choices and approved snapshot, not current
        # controls. The app doesn't keep a cache of past view results.
        approved = app._da_context_loader(source["context"])
        result = views[source["view"]].provider(source["choices"], approved)
        if not isinstance(result, ViewResult):
            raise ValueError("Provider must return ViewResult")
        return next((
            block for block in walk_blocks(result.blocks)
            if isinstance(block, TableSurface) and block.table.id == table_id
        ), None)

    def bind(table_id, *, view=None, choices=None, context=None):
        source = {"table": table_id}
        if view is not None:
            source.update(view=view, choices=choices, context=context)
        return url, signer.dumps(source, salt=_SALT)

    return bind


def _table_data(detail):
    def display(value, kind):
        text = format_value(value, kind, decimals=2 if kind == "number" else None)
        return f"({text[1:]})" if kind != "text" and text.startswith("-") else text

    return {
        "title": detail.title,
        "note": detail.description,
        "columns": [
            {"label": column.label, "numeric": column.value_format != "text"}
            for column in detail.columns
        ],
        "rows": [
            [display(row.get(column.key), column.value_format) for column in detail.columns]
            for row in detail.rows
        ],
    }


def detail_cell(details):
    def render(cell, label, text):
        if cell not in details:
            return text
        year, age = cell
        return html.Button(
            text,
            type="button",
            disable_n_clicks=True,
            className="da-cell-detail-button",
            **{
                "aria-label": f"Details for UWY {year}, {label}: {text}",
                "aria-haspopup": "dialog",
                "data-uwy": year,
                "data-age": age,
                "data-age-label": label,
            },
        )

    return render


def detail_dialog(body, table, binding):
    url, source = binding
    heading = f"da-cell-detail-{uuid4().hex}"
    return html.Div(
        [
            body,
            html.Dialog(
                [
                    html.Div(
                        [
                            html.H2(id=heading),
                            html.Form(
                                html.Button("Close", type="submit", autoFocus=True), method="dialog",
                            ),
                        ],
                        className="da-cell-detail-heading",
                    ),
                    html.P(role="status", className="da-cell-detail-status"),
                    html.Div(className="da-cell-detail-body"),
                ],
                className="da-cell-detail-dialog",
                **{"aria-labelledby": heading},
            ),
        ],
        className="da-cell-details",
        key=heading,
        **{"data-detail-url": url, "data-detail-source": source, "data-triangle-title": table.title},
    )
