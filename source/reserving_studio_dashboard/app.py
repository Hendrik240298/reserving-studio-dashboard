"""Application shell and explicit calculation boundary; no numerical engine."""

from __future__ import annotations

import logging
import secrets
from pathlib import Path

from dash import ALL, Dash, Input, Output, State, dcc, html, no_update
from dash.exceptions import PreventUpdate
from itsdangerous import BadSignature, URLSafeSerializer

from .aio import register_view_callbacks
from .blocks import DataTable, PlotlyFigure
from .link_ratio import register_link_ratio_callbacks
from .model import (
    LinkRatioTriangle,
    TableSurface,
    View,
    _LinkRatioApriori,
    _LinkRatioEmergence,
    _LinkRatioResults,
    validate_assumptions,
    validate_context,
    validate_dashboard,
    walk_blocks,
)
from .rendering import render_block
from .triangle_details import register_triangle_details

logger = logging.getLogger(__name__)


def _can_fill(blocks):
    if len(blocks) != 1:
        return False
    block = blocks[0]
    if isinstance(block, LinkRatioTriangle):
        return block.separate_emergence
    return isinstance(block, (PlotlyFigure, DataTable, TableSurface, View,
                              _LinkRatioEmergence, _LinkRatioResults, _LinkRatioApriori))


def create_app(dashboard, *, calculation=None, page_panels=None):
    """Construct, validate and register; never start a server as an import side effect.

    Browser result envelopes are signed, not secret. The default key is local to
    this application process; restarting it requires reloading open dashboards.
    This MVP deliberately does not implement multi-worker session persistence.
    Native ``page_panels`` are mounted after the named page's analytical blocks;
    their consumer owns unique component IDs and callback registration.
    """
    views = validate_dashboard(dashboard, calculation)
    from dash.development.base_component import Component

    panels = dict(page_panels or {})
    if set(panels) - {page.id for page in dashboard.pages}:
        raise ValueError("page_panels must name existing pages")
    if any(not isinstance(panel, Component) for panel in panels.values()):
        raise ValueError("page_panels must contain native Dash components")
    app = Dash(
        __name__,
        assets_folder=str(Path(__file__).with_name("assets")),
        title=dashboard.title,
        update_title="Updating…",
        suppress_callback_exceptions=True,
        serve_locally=True,
        enable_mcp=False,
    )
    app.server.config["MAX_CONTENT_LENGTH"] = 2_000_000
    signer = URLSafeSerializer(secrets.token_bytes(32), salt="analytical-results-v1")
    initial = validate_context(calculation.initial_context if calculation else {})
    defaults = (
        {field.key: field.default for field in calculation.inputs}
        if calculation
        else {}
    )

    def load_envelope(data):
        try:
            if (
                type(data) is not dict
                or set(data) != {"token"}
                or type(data["token"]) is not str
            ):
                raise ValueError("Invalid result context; reload the application")
            envelope = signer.loads(data["token"])
            validate_context(envelope["context"])
            return envelope
        except (BadSignature, KeyError, TypeError, ValueError) as exc:
            raise ValueError("Invalid result context; reload the application") from exc

    app._da_context_loader = lambda data: validate_context(
        load_envelope(data)["context"]
    )
    app._da_revision_loader = lambda data: load_envelope(data)["revision"]
    static_triangles = {
        block.table.id: block
        for page in dashboard.pages
        for block in walk_blocks(page.blocks)
        if isinstance(block, TableSurface) and block.cell_details
    }
    bind_triangle = register_triangle_details(app, static_triangles, views, signer)

    def layout():
        store = {
            "token": signer.dumps(
                {"context": initial, "revision": 0, "assumptions": defaults}
            )
        }
        nav = html.Nav(
            [
                html.A(
                    page.label,
                    href="#page=" + page.id,
                    id={"component": "Navigation", "part": "link", "key": page.id},
                    className="da-nav-link",
                )
                for page in dashboard.pages
            ],
            **{"aria-label": "Dashboard pages"},
        )
        sidebar = html.Aside(
            [
                html.Div(
                    [
                        html.Span(dashboard.brand, className="da-brand"),
                        html.Button(
                            "←",
                            id="da-sidebar-toggle",
                            className="da-sidebar-toggle",
                            n_clicks=0,
                            **{
                                "aria-label": "Collapse navigation",
                                "aria-expanded": "true",
                                "aria-controls": "da-sidebar-nav",
                            },
                        ),
                    ],
                    className="da-sidebar-head",
                ),
                html.Div(
                    [
                        html.Span("Segment", className="da-sidebar-caption"),
                        html.Strong(dashboard.segment),
                        html.Span(dashboard.valuation),
                    ],
                    className="da-sidebar-context",
                ),
                html.Div(nav, id="da-sidebar-nav", className="da-sidebar-nav"),
                html.Footer(
                    dashboard.description or dashboard.brand,
                    className="da-sidebar-footer",
                ),
            ],
            className="da-sidebar",
        )
        sections = [
            html.Section(
                [
                    html.Header(
                        [
                            html.Div(
                                [
                                    html.H1(page.title or page.label),
                                    html.P(
                                        page.description,
                                        className="da-page-description",
                                    )
                                    if page.description
                                    else None,
                                ]
                            ),
                            html.Span(dashboard.valuation, className="da-valuation"),
                        ],
                        className="da-page-header",
                    ),
                    *[render_block(block, bind_triangle=bind_triangle) for block in page.blocks],
                    *([panels[page.id]] if page.id in panels else []),
                ],
                id={"component": "Navigation", "part": "page", "key": page.id},
                className="da-page",
                hidden=i > 0,
                **({"data-primary-evidence": "true"} if _can_fill(page.blocks) else {}),
            )
            for i, page in enumerate(dashboard.pages)
        ]
        form = []
        if calculation:
            form = [
                html.Section(
                    [
                        html.Div(
                            [
                                html.H2(calculation.title),
                                html.P(
                                    calculation.description
                                    or "Edit assumptions, then calculate. Display controls do not run the model.",
                                    className="da-form-help",
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Label(
                                            field.label,
                                            htmlFor="da-assumption-" + field.key,
                                        ),
                                        dcc.Input(
                                            id="da-assumption-" + field.key,
                                            type="number",
                                            value=field.default,
                                            min=field.minimum,
                                            max=field.maximum,
                                            step=field.step,
                                            debounce=True,
                                        ),
                                    ],
                                    className="da-number-input",
                                )
                                for field in calculation.inputs
                            ]
                            + [
                                html.Button(
                                    calculation.button_label,
                                    id="da-calculate",
                                    n_clicks=0,
                                    className="da-primary-button",
                                )
                            ],
                            className="da-calculation-inputs",
                        ),
                        html.Div(
                            "",
                            id="da-calculation-status",
                            role="status",
                        ),
                        html.Div(id="da-calculation-dirty", role="status"),
                        html.Div(
                            id="da-calculation-error",
                            role="alert",
                            className="da-error",
                        ),
                    ],
                    className="da-card da-calculation",
                )
            ]
        if calculation and calculation.page_id:
            for page, section in zip(dashboard.pages, sections, strict=True):
                if page.id == calculation.page_id:
                    if calculation.position == "after":
                        section.children.extend(form)
                    else:
                        section.children[1:1] = form
                    break
            form = []
        return html.Div(
            [
                dcc.Location(id="da-location", refresh=False),
                dcc.Store(id="dashboard-context", data=store, storage_type="memory"),
                dcc.Store(id="da-layout-signal"),
                html.A("Skip to analysis", href="#da-main", className="da-skip-link"),
                sidebar,
                html.Main(
                    [*form, *sections]
                    if not calculation or calculation.position == "before"
                    else [*sections, *form],
                    id="da-main",
                    tabIndex=-1,
                    className="da-main",
                ),
            ],
            id="da-shell",
            className="da-shell",
        )

    app.layout = layout

    # Graphs mounted in a hidden page initially use Plotly's fallback width.
    # Notify the native responsive graph after React has applied visibility/size.
    app.clientside_callback(
        """function(pages, shell) {
            requestAnimationFrame(function() {
                window.daViewportEvidence?.();
                window.dispatchEvent(new Event('resize'));
            });
            return window.dash_clientside.no_update;
        }""",
        Output("da-layout-signal", "data"),
        Input({"component": "Navigation", "part": "page", "key": ALL}, "hidden"),
        Input("da-shell", "className"),
    )

    @app.callback(
        Output({"component": "Navigation", "part": "page", "key": ALL}, "hidden"),
        Output({"component": "Navigation", "part": "link", "key": ALL}, "className"),
        Output({"component": "Navigation", "part": "link", "key": ALL}, "aria-current"),
        Input("da-location", "hash"),
    )
    def navigate(fragment):
        if fragment == "#da-main":
            # The skip link moves keyboard focus, not the selected analysis page.
            raise PreventUpdate
        selected = (fragment or "").removeprefix("#page=").lstrip("#")
        if selected not in {p.id for p in dashboard.pages}:
            selected = dashboard.pages[0].id
        return (
            [p.id != selected for p in dashboard.pages],
            [
                "da-nav-link" + (" is-active" if p.id == selected else "")
                for p in dashboard.pages
            ],
            ["page" if p.id == selected else "false" for p in dashboard.pages],
        )

    @app.callback(
        Output("da-shell", "className"),
        Output("da-sidebar-toggle", "children"),
        Output("da-sidebar-toggle", "aria-label"),
        Output("da-sidebar-toggle", "aria-expanded"),
        Input("da-sidebar-toggle", "n_clicks"),
    )
    def toggle(clicks):
        collapsed = bool((clicks or 0) % 2)
        return (
            "da-shell" + (" is-collapsed" if collapsed else ""),
            "→" if collapsed else "←",
            "Open navigation" if collapsed else "Collapse navigation",
            "false" if collapsed else "true",
        )

    register_view_callbacks(app, views.values(), bind_triangle=bind_triangle)
    for page in dashboard.pages:
        for block in walk_blocks(page.blocks):
            if isinstance(block, LinkRatioTriangle):
                register_link_ratio_callbacks(app, block)

    if calculation:
        numeric_states = [
            State("da-assumption-" + f.key, "value") for f in calculation.inputs
        ]

        @app.callback(
            Output("dashboard-context", "data"),
            Output("da-calculation-status", "children"),
            Output("da-calculation-error", "children"),
            Input("da-calculate", "n_clicks"),
            *numeric_states,
            State("dashboard-context", "data"),
            prevent_initial_call=True,
            running=[(Output("da-calculate", "disabled"), True, False)],
        )
        def calculate(clicks, *args):
            if not clicks:
                raise PreventUpdate
            try:
                envelope = load_envelope(args[-1])
                values = validate_assumptions(
                    calculation,
                    dict(
                        zip((f.key for f in calculation.inputs), args[:-1], strict=True)
                    ),
                )
                result = validate_context(calculation.calculate(values))
                revision = envelope["revision"] + 1
                token = signer.dumps(
                    {"context": result, "revision": revision, "assumptions": values}
                )
                return {"token": token}, f"Calculation {revision} applied.", ""
            except Exception:
                logger.exception(
                    "Calculation failed; previous approved context retained"
                )
                return (
                    no_update,
                    no_update,
                    "Calculation failed. Previous results are unchanged. Check the assumptions and retry.",
                )

        @app.callback(
            Output("da-calculation-dirty", "children"),
            *[Input("da-assumption-" + f.key, "value") for f in calculation.inputs],
            Input("dashboard-context", "data"),
        )
        def dirty(*args):
            try:
                previous = load_envelope(args[-1])["assumptions"]
                current = dict(
                    zip((f.key for f in calculation.inputs), args[:-1], strict=True)
                )
                return (
                    ""
                    if current == previous
                    else "Unapplied changes — press Calculate."
                )
            except ValueError:
                return "Reload the application to restore the result context."

    return app
