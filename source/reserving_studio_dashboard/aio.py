"""Compound analytical views with app-local provider dispatch."""

from __future__ import annotations

import json
import logging
from functools import partial

from dash import ALL, MATCH, Input, Output, State, ctx, dcc, html, no_update

logger = logging.getLogger(__name__)


def register_view_callbacks(app, views, *, bind_triangle=None):
    """Register reusable callbacks against this app's own immutable definitions."""
    from .model import validate_choices, validate_context
    from .rendering import render_result, tracker_update

    registry = {}
    for view in views:
        if view.id in registry:
            raise ValueError(f"duplicate view id: {view.id}")
        registry[view.id] = view
    ids = ViewAIO.ids

    # A browser-issued request number identifies the latest inputs even when
    # the same selection is revisited. The server only prepares a response.
    app.clientside_callback(
        "function(values, context, prior) { return (prior || 0) + 1; }",
        Output(ids.request(MATCH), "data"),
        Input(ids.control(MATCH, ALL), "value"),
        Input("dashboard-context", "data"),
        State(ids.request(MATCH), "data"),
    )
    app.clientside_callback(
        """function(result, latest, mounted, hasEvidence) {
            const {no_update, set_props} = window.dash_clientside;
            const unchanged = [no_update, no_update, no_update, no_update];
            if (!result || result.request !== latest) {
                return unchanged;
            }
            if (result.updates) {
                if (result.signature !== mounted) return unchanged;
                for (const [target, props] of result.updates) set_props(target, props);
                return [no_update, '', no_update, no_update];
            }
            if (result.error) {
                const error = hasEvidence === 'true'
                    ? 'Unable to update this view. Showing the last successful result, '
                        + 'which may not match the current selections.'
                    : result.error;
                return [no_update, error, no_update, no_update];
            }
            return [result.body, '', result.signature, String(result.has_evidence)];
        }""",
        Output(ids.body(MATCH), "children"),
        Output(ids.error(MATCH), "children"),
        Output(ids.body(MATCH), "data-tracker-render"),
        Output(ids.body(MATCH), "data-has-evidence"),
        Input(ids.response(MATCH), "data"),
        State(ids.request(MATCH), "data"),
        State(ids.body(MATCH), "data-tracker-render"),
        State(ids.body(MATCH), "data-has-evidence"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output(ids.response(MATCH), "data"),
        Input(ids.request(MATCH), "data"),
        State(ids.control(MATCH, ALL), "value"),
        State("dashboard-context", "data"),
        State(ids.control(MATCH, ALL), "id"),
        State(ids.root(MATCH), "id"),
        State(ids.body(MATCH), "data-tracker-render"),
    )
    def render_view(request, values, context, control_ids, root_id, previous_tracker):
        if request is None:
            return no_update
        try:
            block = registry[root_id["aio_id"]]
            if root_id != ids.root(block.id) or ctx.outputs_list != {
                "id": ids.response(block.id), "property": "data",
            }:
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
            bind = (
                partial(bind_triangle, view=block.id, choices=choices.copy(), context=context)
                if bind_triangle is not None else None
            )
            result = block.provider(choices, approved)
            body = render_result(result, block, choices, bind_triangle=bind)
            revision_loader = getattr(app, "_da_revision_loader", None)
            revision = str(revision_loader(context)) if revision_loader else None
            if result.rows and len(result.blocks) == 1:
                updates, signature = tracker_update(
                    body, previous_tracker, revision is not None
                )
                if updates:
                    if revision is not None:
                        updates.append((ids.result(block.id), {"data-result-revision": revision}))
                    return {"request": request, "updates": updates, "signature": signature, "error": ""}
            else:
                signature = ""
            if revision is not None:
                body = html.Div(
                    body,
                    id=ids.result(block.id),
                    className="da-result",
                    **{"data-result-revision": revision},
                )
            return {
                "request": request,
                "body": body,
                "signature": signature,
                "has_evidence": bool(result.blocks or result.rows),
                "error": "",
            }
        except Exception:
            logger.exception("Analytical view update failed")
            return {"request": request, "error": "Unable to update this view. Please try again."}

    # Selecting a year is local UI state, like the dropdown. A server reply
    # from a past row click must never become a new selection intent.
    app.clientside_callback(
        """function(clicks, rows, current, options) {
            const {callback_context, no_update} = window.dash_clientside;
            const row = callback_context.triggered_id;
            if (!row || row.part !== 'row' || row.uwy === current) return no_update;
            const index = rows.findIndex(id => id.uwy === row.uwy && id.aio_id === row.aio_id);
            if (!Number.isInteger(clicks[index]) || clicks[index] <= 0) return no_update;
            return options.some(option => (option.value ?? option) === row.uwy)
                ? row.uwy : no_update;
        }""",
        Output(ids.control(MATCH, "uwy"), "value"),
        Input(ids.row(MATCH, ALL), "n_clicks"),
        State(ids.row(MATCH, ALL), "id"),
        State(ids.control(MATCH, "uwy"), "value"),
        State(ids.control(MATCH, "uwy"), "options"),
        prevent_initial_call=True,
    )


def render_choice(choice, control_id):
    if getattr(choice, "presentation", "select") == "segmented":
        return html.Fieldset(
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
    return html.Div(
        [
            html.Label(
                choice.label,
                htmlFor=control_id if isinstance(control_id, str) else json.dumps(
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
        def request(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "request"}

        @staticmethod
        def response(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "response"}

        @staticmethod
        def result(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "result"}

        @staticmethod
        def summary(aio_id):
            return {"component": "AnalyticalView", "aio_id": aio_id, "part": "summary"}

        @staticmethod
        def row(aio_id, uwy):
            return {
                "component": "AnalyticalView",
                "aio_id": aio_id,
                "part": "row",
                "uwy": uwy,
            }

    def __init__(self, block, context=None):
        controls = [
            render_choice(choice, self.ids.control(block.id, choice.key))
            for choice in block.controls
        ]
        body = html.Div(
            id=self.ids.body(block.id),
            className="da-view-body",
            **{"data-tracker-render": "", "data-has-evidence": "false"},
        )
        # Track server work for ordinary views, but keep tracker evidence visible.
        response = dcc.Store(id=self.ids.response(block.id))
        tracker_controls = any(choice.key == "uwy" for choice in block.controls)
        evidence = [body, response] if tracker_controls else [dcc.Loading([body, response])]
        super().__init__(
            [
                html.Header(
                    [html.H2(block.title), html.Div(controls, className="da-controls")],
                    className="da-view-header",
                ),
                html.Div(
                    id=self.ids.error(block.id), role="alert", className="da-view-error"
                ),
                dcc.Store(id=self.ids.request(block.id)),
                *evidence,
            ],
            id=self.ids.root(block.id),
            className="da-card da-view",
        )
