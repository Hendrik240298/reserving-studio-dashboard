"""Compound analytical views with app-local provider dispatch."""

from __future__ import annotations

import json
import logging

from dash import ALL, MATCH, Input, Output, State, ctx, dcc, html, no_update

logger = logging.getLogger(__name__)


def register_view_callbacks(app, views):
    """Register reusable callbacks against this app's own immutable definitions."""
    from .model import validate_choices, validate_context
    from .rendering import render_result

    registry = {}
    for view in views:
        if view.id in registry:
            raise ValueError(f"duplicate view id: {view.id}")
        registry[view.id] = view
    ids = ViewAIO.ids

    @app.callback(
        Output(ids.body(MATCH), "children"),
        Output(ids.error(MATCH), "children"),
        Input(ids.control(MATCH, ALL), "value"),
        Input("dashboard-context", "data"),
        State(ids.control(MATCH, ALL), "id"),
        State(ids.root(MATCH), "id"),
    )
    def render_view(values, context, control_ids, root_id):
        try:
            block = registry[root_id["aio_id"]]
            if root_id != ids.root(block.id) or ctx.outputs_list != [
                {"id": ids.body(block.id), "property": "children"},
                {"id": ids.error(block.id), "property": "children"},
            ]:
                raise ValueError("Invalid view identity")
            if len(control_ids) != len(block.controls) or len(values) != len(
                control_ids
            ):
                raise ValueError("Invalid control count")
            supplied = {}
            for control_id, value in zip(control_ids, values, strict=True):
                key = control_id["key"]
                if control_id != ids.control(block.id, key) or key in supplied:
                    raise ValueError("Invalid control identity")
                supplied[key] = value
            choices = validate_choices(block, supplied)
            choices = {choice.key: choices[choice.key] for choice in block.controls}
            loader = getattr(app, "_da_context_loader", None)
            approved = loader(context) if loader else context
            # Validation also takes a JSON-deep copy; providers cannot mutate
            # an app loader's shared prepared context or the request payload.
            approved = validate_context({} if approved is None else approved)
            result = block.provider(choices, approved)
            body = render_result(result, block, choices)
            revision_loader = getattr(app, "_da_revision_loader", None)
            if revision_loader:
                revision = revision_loader(context)
                body = html.Div(
                    [
                        html.Small(
                            f"Approved result · {revision}"
                            if revision
                            else "Prepared baseline",
                            className="da-view-revision",
                        ),
                        body,
                    ],
                    className="da-result",
                    **{"data-result-revision": str(revision)},
                )
            return body, ""
        except Exception:
            logger.exception("Analytical view update failed")
            return no_update, "Unable to update this view. Please try again."

    @app.callback(
        Output(ids.control(MATCH, "uwy"), "value"),
        Input(ids.row(MATCH, ALL), "n_clicks"),
        State(ids.row(MATCH, ALL), "id"),
        State(ids.root(MATCH), "id"),
        State(ids.control(MATCH, "uwy"), "value"),
        prevent_initial_call=True,
    )
    def navigate_year(clicks, row_ids, root_id, current):
        triggered = ctx.triggered_id
        if triggered is None:
            return no_update
        try:
            block = registry[root_id["aio_id"]]
            if root_id != ids.root(block.id) or ctx.outputs_list != {
                "id": ids.control(block.id, "uwy"),
                "property": "value",
            }:
                raise ValueError("Invalid view identity")
            control = next(choice for choice in block.controls if choice.key == "uwy")
            year = triggered["uwy"]
            if (
                type(year) is not str
                or year not in control.options
                or triggered != ids.row(block.id, year)
            ):
                raise ValueError("Invalid navigator year")
            if len(clicks) != len(row_ids):
                raise ValueError("Invalid navigator count")
            rows = {}
            for row_id, count in zip(row_ids, clicks, strict=True):
                row_year = row_id["uwy"]
                if (
                    row_id != ids.row(block.id, row_year)
                    or row_year not in control.options
                    or row_year in rows
                ):
                    raise ValueError("Invalid navigator identity")
                rows[row_year] = count
            count = rows[year]
            if type(count) is not int or count <= 0 or year == current:
                return no_update
            return year
        except (KeyError, TypeError, ValueError, StopIteration):
            logger.exception("Analytical view navigation rejected")
            return no_update


class ViewAIO(html.Section):
    """A view owns its labelled controls, atomic result body and visible errors."""

    class ids:
        @staticmethod
        def root(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "root"}

        @staticmethod
        def control(aio_id, key):
            return {
                "component": "AnalyticalView",
                "aio_id": aio_id,
                "part": "control",
                "key": key,
            }

        @staticmethod
        def body(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "body"}

        @staticmethod
        def error(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "error"}

        @staticmethod
        def row(aio_id, uwy):
            return {
                "component": "AnalyticalView",
                "aio_id": aio_id,
                "part": "row",
                "uwy": uwy,
            }

    def __init__(self, block, context=None):
        controls = []
        for choice in block.controls:
            control_id = self.ids.control(block.id, choice.key)
            if getattr(choice, "presentation", "select") == "segmented":
                controls.append(
                    html.Fieldset(
                        [
                            html.Legend(choice.label),
                            dcc.RadioItems(
                                id=control_id,
                                options=list(choice.options),
                                value=choice.default,
                                inline=True,
                                className="da-segmented-input",
                            ),
                        ],
                        className="da-control da-segmented-control",
                    )
                )
                continue
            controls.append(
                html.Div(
                    [
                        html.Label(
                            choice.label,
                            htmlFor=json.dumps(
                                control_id, sort_keys=True, separators=(",", ":")
                            ),
                        ),
                        dcc.Dropdown(
                            id=control_id,
                            # Dash 4 names its trigger from the selected option rather
                            # than the external label. Rich labels preserve both the
                            # control name and selected value for assistive technology.
                            options=[
                                {
                                    "label": html.Span(
                                        [
                                            html.Span(
                                                f"{choice.label}: ",
                                                style={
                                                    "position": "absolute",
                                                    "width": "1px",
                                                    "height": "1px",
                                                    "padding": 0,
                                                    "margin": "-1px",
                                                    "overflow": "hidden",
                                                    "clip": "rect(0, 0, 0, 0)",
                                                    "whiteSpace": "nowrap",
                                                    "border": 0,
                                                },
                                            ),
                                            option,
                                        ]
                                    ),
                                    "value": option,
                                }
                                for option in choice.options
                            ],
                            value=choice.default,
                            clearable=False,
                            searchable=False,
                        ),
                    ],
                    className="da-control",
                )
            )
        super().__init__(
            [
                html.Header(
                    [html.H2(block.title), html.Div(controls, className="da-controls")],
                    className="da-view-header",
                ),
                html.Div(
                    id=self.ids.error(block.id), role="alert", className="da-view-error"
                ),
                dcc.Loading(
                    html.Div(id=self.ids.body(block.id), className="da-view-body")
                ),
            ],
            id=self.ids.root(block.id),
            className="da-card da-view",
        )
