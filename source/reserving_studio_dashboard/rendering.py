"""One rendering contract for static evidence and coherent interactive results."""

from __future__ import annotations

import json
import math
from decimal import Decimal
from hashlib import sha256
from html import escape
from urllib.parse import quote

import dash_ag_grid as dag
import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html
from plotly.io.json import to_json_plotly

from .blocks import (
    DataTable,
    Grid,
    KeyValueList,
    MetricGrid,
    PlotlyFigure,
    TextBlock,
)
from .model import (
    LinkRatioTriangle,
    TableSurface,
    View,
    ViewResult,
    _LinkRatioApriori,
    _LinkRatioEmergence,
    _LinkRatioResults,
    validate_evidence,
)

PALETTE = (
    "#2563eb",
    "#b91c1c",
    "#15803d",
    "#7c3aed",
    "#c2410c",
    "#0e7490",
    "#a21caf",
    "#4d7c0f",
    "#4338ca",
    "#475569",
)
GRAPH_CONFIG = {
    "displayModeBar": True,
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}


def is_missing(value):
    return (
        value is None
        or value is pd.NA
        or (isinstance(value, (float, Decimal)) and math.isnan(value))
    )


def format_value(value, kind="text", *, scale=1.0, decimals=None):
    if is_missing(value):
        return "—"
    if kind == "text":
        return str(value)
    if isinstance(value, bool) or not math.isfinite(value):
        raise ValueError("Numeric evidence must be finite or explicitly missing")
    value = float(value) / scale
    if not math.isfinite(value):
        raise ValueError("Display scaling overflow")
    if kind == "percent":
        value *= 100
        if not math.isfinite(value):
            raise ValueError("Percentage display overflow")
        return f"{value:.1f}%"
    if kind == "amount":
        return f"{value:,.{0 if decimals is None else decimals}f}"
    if decimals is not None:
        return f"{value:,.{decimals}f}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _card(title, children, *, class_name="", show_title=True):
    return html.Section(
        ([html.H2(title)] if title and show_title else []) + list(children),
        className=f"da-card {class_name}".strip(),
    )


def styled_figure(
    figure, identity, *, selected=None, trace_indices=None, policy="dashboard"
):
    """Clone before styling; one user's display never mutates another's figure."""
    fig = go.Figure(figure)
    if trace_indices:
        if selected not in trace_indices or len(set(trace_indices.values())) != len(
            trace_indices
        ):
            raise ValueError("Tracker selected UWY or trace mapping is invalid")
        for index in trace_indices.values():
            if (
                type(index) is not int
                or index < 0
                or index >= len(fig.data)
                or fig.data[index].type not in ("scatter", "scattergl")
            ):
                raise ValueError(
                    "Tracker mapping requires distinct Scatter/Scattergl traces"
                )
    if policy == "preserve":
        # Author owns chart semantics/style; the frame owns physical dimensions.
        fig.update_layout(autosize=True, height=None, width=None, uirevision=identity)
        return fig
    fig.update_layout(
        template="plotly_white",
        title=None,
        autosize=True,
        height=None,
        font={
            "family": "Inter, ui-sans-serif, system-ui, sans-serif",
            "size": 13,
            "color": "#273641",
        },
        paper_bgcolor="white",
        plot_bgcolor="white",
        margin={"t": 48, "r": 36, "b": 180, "l": 80},
        legend={
            "orientation": "h",
            "xref": "container",
            "yref": "container",
            "x": 0.02,
            "y": 0.02,
            "xanchor": "left",
            "yanchor": "bottom",
            "maxheight": 0.28,
        },
        uirevision=identity,
    )
    for index, trace in enumerate(fig.data):
        if (
            trace.type in ("scatter", "scattergl")
            and not trace.line.color
            and trace.line.width != 0
        ):
            trace.line.color = PALETTE[index % len(PALETTE)]
    if trace_indices:
        # Mapped trackers reserve the paper for evidence, not an external legend.
        fig.update_layout(
            margin={"t": 48, "r": 24, "b": 58, "l": 72},
            legend={
                "orientation": "v",
                "xref": "paper",
                "yref": "paper",
                "x": 0.985,
                "y": 0.025,
                "xanchor": "right",
                "yanchor": "bottom",
                "font": {"size": 11},
                "bgcolor": "rgba(255,255,255,0.82)",
                "tracegroupgap": 0,
                "itemsizing": "constant",
            },
        )
        for year, index in trace_indices.items():
            trace = fig.data[index]
            active = year == selected
            color = "#16835b" if active else "#87958d"
            trace.update(
                line={"color": color, "width": 3 if active else 1},
                marker={"color": color, "size": 6 if active else 4},
                opacity=1 if active else 0.18,
                showlegend=active,
            )
    return fig


def _triangle(surface, *, show_caption, cell_content=None, footer=None, row_header=None, header=None):
    table = surface.table
    cols = table.columns
    ranges = {}
    if surface.color_scale == "column":
        for col in cols[1:]:
            if col.value_format == "text":
                continue
            values = [
                float(row[col.key])
                for row in table.rows
                if not is_missing(row.get(col.key))
            ]
            if values:
                magnitude = max(map(abs, values)) or 1
                normalized = [value / magnitude for value in values]
                ranges[col.key] = (magnitude, min(normalized), max(normalized))
    rows = []
    for row in table.rows:
        cells = []
        latest = max(
            (
                i
                for i, col in enumerate(cols)
                if i > 0 and not is_missing(row.get(col.key))
            ),
            default=-1,
        )
        for i, col in enumerate(cols):
            value = row.get(col.key)
            unavailable = (
                str(row.get(cols[0].key)), col.key
            ) in surface.unavailable_cells
            future = i > 0 and is_missing(value) and not unavailable
            text = (
                ""
                if future
                else format_value(
                    value,
                    col.value_format,
                    scale=surface.amount_scale if col.value_format == "amount" else 1,
                    decimals=(
                        (2 if surface.amount_scale != 1 else 0)
                        if col.value_format == "amount"
                        else surface.number_decimals
                    ),
                )
            )
            negative = (
                not future
                and not is_missing(value)
                and col.value_format != "text"
                and value < 0
            )
            if negative:
                text = f"({text[1:]})"
            classes = (
                ["da-future"] if future else ["da-unavailable"] if unavailable else []
            )
            if negative:
                classes.append("da-negative")
            if i == latest:
                classes.append("da-latest")
            style = {}
            if not is_missing(value) and col.key in ranges:
                magnitude, low, high = ranges[col.key]
                position = (
                    (float(value) / magnitude - low) / (high - low)
                    if high != low else 0.5
                )
                # Quiet warm-to-cool fill; text/negative styling remains readable.
                start, end = (250, 235, 214), (214, 235, 229)
                rgb = tuple(round(a + position * (b - a)) for a, b in zip(start, end, strict=True))
                if high == low:
                    rgb = (242, 244, 243)
                style["backgroundColor"] = "rgb" + str(rgb)
            if cell_content is not None and i > 0 and not (future or unavailable):
                text = cell_content((str(row[cols[0].key]), col.key), col.label, text)
            if i == 0 and row_header is not None:
                cells.append(html.Th(row_header(str(value)), scope="row"))
                continue
            cells.append(
                html.Td(
                    text,
                    style=style,
                    className=" ".join(classes),
                    title="Unobserved" if future else "Unavailable" if unavailable else str(value),
                    **{"data-value": "" if future or unavailable else str(value)},
                )
            )
        rows.append(html.Tr(cells))
    return html.Div(
        html.Table(
            ([html.Caption(table.title)] if show_caption else [])
            + [
                header if header is not None else html.Thead(html.Tr([html.Th(c.label, scope="col") for c in cols])),
                html.Tbody(rows),
            ] + ([footer] if footer is not None else []),
            className="da-development-table",
            **{"aria-label": table.title, "data-color-scale": surface.color_scale or "none"},
        ),
        className="da-table-scroll",
        tabIndex=0,
        **{"aria-label": "Scrollable development triangle"},
    )


def _records(surface, identity):
    table = surface.table
    formats = {
        "amount": "(,.2f" if surface.amount_scale != 1 else "(,.0f",
        "number": "(,.2f",
        "percent": "(.1%",
    }
    if surface.number_decimals is not None:
        formats["number"] = f"(,.{surface.number_decimals}f"
    columns = []
    filter_options = {}
    for column in table.columns:
        definition = {
            "field": column.key,
            "headerName": column.label,
            "minWidth": 76 if column.value_format == "text" else 110,
            "flex": 0.75 if column.value_format == "text" else 1,
            "filter": True,
            "sortable": True,
            "resizable": True,
        }
        if column.filter == "values":
            filter_options["enableFilterHandlers"] = True
            definition["filter"] = {
                "component": "RsdRecordValueFilter",
                "doesFilterPass": {"function": "rsdRecordValuePass"},
            }
        if column.value_format != "text":
            definition["type"] = "numericColumn"
            definition["cellClassRules"] = {
                "da-negative": "params.value != null && params.value < 0"
            }
            scale = surface.amount_scale if column.value_format == "amount" else 1
            definition["valueFormatter"] = {
                "function": f"params.value == null ? '—' : d3.format('{formats[column.value_format]}')(params.value / {scale!r})"
            }
        columns.append(definition)
    rows = _record_rows(table)
    return dag.AgGrid(
        id=identity,
        columnDefs=columns,
        rowData=rows,
        defaultColDef={"minWidth": 76},
        dashGridOptions={
            "theme": {
                "function": "themeQuartz.withParams({fontFamily: 'inherit', fontSize: 'var(--da-table-font)', foregroundColor: 'var(--da-table-ink)', headerBackgroundColor: 'var(--da-table-head)', borderColor: 'var(--da-table-line)', accentColor: 'var(--da-green)', wrapperBorderRadius: 'var(--da-table-radius)'})"
            },
            "animateRows": False,
            "ensureDomOrder": True,
            "rowHeight": 34,
            "headerHeight": 38,
            "suppressCellFocus": False,
            **filter_options,
        },
        className="da-record-table",
        style={
            "height": f"{min(560, 38 + 34 * max(1, len(rows)) + 18)}px",
            "width": "100%",
        },
        enableEnterpriseModules=False,
    )


def _record_rows(table):
    return [
        {
            col.key: None
            if is_missing(row.get(col.key))
            else str(row[col.key])
            if col.value_format == "text"
            else float(row[col.key])
            for col in table.columns
        }
        for row in table.rows
    ]


def _evidence_id(view, kind, block):
    """Keep static evidence, view instances and component kinds disjoint."""
    return {
        "component": "AnalyticalEvidence",
        "view": view,
        "kind": kind,
        "block": block,
    }


def _evidence_figure(block, identifier, *, selected=None, trace_indices=None):
    return styled_figure(
        block.figure,
        json.dumps(identifier, sort_keys=True, separators=(",", ":")),
        policy=block.style_policy,
        selected=selected,
        trace_indices=trace_indices,
    )


def render_block(
    block, namespace="", *, show_title=True, selected=None, trace_indices=None, bind_triangle=None
):
    validate_evidence(block)
    if isinstance(block, (LinkRatioTriangle, _LinkRatioResults, _LinkRatioApriori, _LinkRatioEmergence)):
        from .link_ratio import render_editor, render_emergence, render_results
        from .link_ratio_controls import render_apriori

        if isinstance(block, LinkRatioTriangle):
            return render_editor(block)
        if isinstance(block, _LinkRatioApriori):
            return render_apriori(block.source)
        if isinstance(block, _LinkRatioEmergence):
            return render_emergence(block.source)
        return render_results(block.source)
    if isinstance(block, View):
        from .aio import ViewAIO

        return ViewAIO(block)
    if isinstance(block, MetricGrid):
        return html.Div(
            [
                html.Div(
                    [
                        html.Span(m.label, className="da-metric-label"),
                        html.Strong(format_value(m.value, m.value_format)),
                        html.Small(m.detail) if m.detail else None,
                    ],
                    className="da-metric",
                )
                for m in block.metrics
            ],
            className="da-metrics",
        )
    if isinstance(block, PlotlyFigure):
        identifier = _evidence_id(namespace, "plot", block.id)
        graph = dcc.Graph(
            id=identifier,
            figure=_evidence_figure(
                block, identifier, selected=selected, trace_indices=trace_indices,
            ),
            config=GRAPH_CONFIG,
            responsive=True,
            className="da-chart",
            style={"width": "100%"},
        )
        return _card(
            block.title,
            (
                [html.P(block.description, className="da-block-description")]
                if block.description
                else []
            )
            + [html.Div(graph, className="da-chart-frame")],
            class_name="da-plot-card",
            show_title=show_title,
        )
    if isinstance(block, (TableSurface, DataTable)):
        surface = block if isinstance(block, TableSurface) else TableSurface(block)
        table = surface.table
        identifier = _evidence_id(namespace, "table", table.id)
        if surface.cell_details and bind_triangle is not None:
            from .triangle_details import detail_cell, detail_dialog

            body = detail_dialog(
                _triangle(surface, show_caption=not show_title, cell_content=detail_cell(surface.cell_details)),
                table,
                bind_triangle(table.id),
            )
        elif surface.triangular:
            body = _triangle(surface, show_caption=not show_title)
        else:
            body = _records(surface, identifier)
        return _card(
            table.title,
            (
                [html.P(table.description, className="da-block-description")]
                if table.description
                else []
            )
            + (
                [html.P(surface.amount_unit, className="da-block-description")]
                if surface.amount_unit and surface.amount_unit not in table.title
                else []
            )
            + [body],
            class_name="da-table-card",
            show_title=show_title,
        )
    if isinstance(block, TextBlock):
        return _card(
            block.title,
            [html.P(text) for text in block.paragraphs],
            class_name="da-prose",
            show_title=show_title,
        )
    if isinstance(block, KeyValueList):
        return _card(
            block.title,
            [html.Dl([html.Div([html.Dt(k), html.Dd(v)]) for k, v in block.values])],
            show_title=show_title,
        )
    if isinstance(block, Grid):
        return html.Div(
            [
                html.Div(
                    render_block(child, namespace, bind_triangle=bind_triangle),
                    style={"minWidth": 0},
                )
                for child in block.blocks
            ],
            className="da-grid",
            style={
                "--da-columns": " ".join(
                    f"minmax(0, {weight}fr)" for weight in block.column_percentages
                ),
                "alignItems": "stretch" if block.equal_height else "start",
            },
        )
    raise ValueError(f"Unsupported block {type(block).__name__}")


def _sparkline(values, label):
    """Gaps split SVG paths; never draw a fictitious line through unknown quarters."""
    observed = [i for i, v in enumerate(values) if not is_missing(v) and math.isfinite(v)]
    finite = [float(values[i]) for i in observed]
    if not finite:
        return html.Span("—", className="da-sparkline-empty")
    # Normalize before subtraction/multiplication so finite extremes stay bounded.
    magnitude = max(abs(v) for v in finite) or 1
    finite = [v / magnitude for v in finite]
    low, high = min(0, min(finite)), max(finite)
    span = high - low or 1
    first, last = observed[0], observed[-1]
    paths, current = [], []
    for i, value in enumerate(values):
        if is_missing(value) or not math.isfinite(value):
            if current:
                paths.append(current)
                current = []
        else:
            current.append(
                (
                    3 + 110 * (i - first) / (last - first) if last > first else 58,
                    27 - 24 * (float(value) / magnitude - low) / span,
                )
            )
    if current:
        paths.append(current)
    areas = "".join(
        f'<polygon points="{p[0][0]:.2f},27.00 '
        + " ".join(f"{x:.2f},{y:.2f}" for x, y in p)
        + f' {p[-1][0]:.2f},27.00" fill="#16835b" fill-opacity="0.14"/>'
        for p in paths
        if len(p) > 1
    )
    drawing = "".join(
        '<polyline points="'
        + " ".join(f"{x:.2f},{y:.2f}" for x, y in p)
        + '" fill="none" stroke="#16835b" stroke-width="1.25" vector-effect="non-scaling-stroke"/>'
        for p in paths
    )
    dots = "".join(
        f'<circle cx="{p[-1][0]:.2f}" cy="{p[-1][1]:.2f}" r="1.8" fill="#16835b"/>'
        for p in paths
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 116 32" preserveAspectRatio="none"><title>{escape(label)}</title>{areas}{drawing}{dots}</svg>'
    return html.Img(
        src="data:image/svg+xml;charset=utf-8," + quote(svg),
        alt=label,
        className="da-sparkline",
    )


def _compact_amount(value):
    """SI suffixes are display labels only; full values stay in accessible text."""
    raw = format_value(value, "amount")
    if is_missing(value):
        return raw
    magnitude = abs(float(value))
    if magnitude >= 1e15:
        text = f"{magnitude:.1e}"
    else:
        scale, suffix = next(
            (
                (scale, suffix)
                for scale, suffix in ((1e12, "t"), (1e9, "b"), (1e6, "m"), (1e3, "k"))
                if magnitude >= scale
            ),
            (1, ""),
        )
        text = f"{magnitude / scale:.1f}".rstrip("0").rstrip(".") + suffix
    return f"({text})" if value < 0 else text


def render_result(result, block, choices, *, bind_triangle=None):
    if not isinstance(result, ViewResult):
        raise ValueError("Provider must return ViewResult")

    items = list(result.blocks)
    seen = set()

    def static_only(item):
        if isinstance(item, (View, LinkRatioTriangle, _LinkRatioResults, _LinkRatioApriori, _LinkRatioEmergence)):
            raise ValueError(
                "A view provider returns static evidence, not nested interactive lifecycles"
            )
        if isinstance(item, Grid):
            for child in item.blocks:
                static_only(child)

    for item in items:
        static_only(item)
        validate_evidence(item, f"views/{block.id}", seen)
    if result.trace_indices:
        figures = [i for i, item in enumerate(items) if isinstance(item, PlotlyFigure)]
        if len(figures) != 1:
            raise ValueError("A mapped tracker requires exactly one chart")

    body = [
        render_block(
            item,
            block.id,
            show_title=getattr(item, "title", None) != block.title,
            selected=choices.get("uwy") if isinstance(item, PlotlyFigure) else None,
            trace_indices=result.trace_indices
            if isinstance(item, PlotlyFigure)
            else None,
            bind_triangle=bind_triangle,
        )
        for item in items
    ]
    if not result.rows:
        return html.Div(body, className="da-view-content")
    from .aio import ViewAIO

    years = [r.uwy for r in result.rows]
    allowed = next((c.options for c in block.controls if c.key == "uwy"), ())
    if len(set(years)) != len(years) or set(years) != set(allowed):
        raise ValueError("Navigator rows must match the approved UWY control")
    # Validate before relative-size math, then normalize before squaring.
    for row in result.rows:
        format_value(row.primary_value, "amount")
    magnitude = (
        max(
            (
                abs(float(row.primary_value))
                for row in result.rows
                if not is_missing(row.primary_value)
            ),
            default=0,
        )
        or 1
    )
    buttons = []
    headings = ["UWY"]
    columns = ["44px"]
    if block.show_ratio:
        headings.append("Selected LR")
        columns.append("minmax(58px, .45fr)")
    headings.extend((block.primary_label, block.first_sparkline_label))
    columns.extend(("minmax(60px, .5fr)", "minmax(80px, 1.2fr)"))
    if block.second_sparkline_label:
        headings.append(block.second_sparkline_label)
        columns.append("minmax(80px, 1.2fr)")
    for row in result.rows:
        active = row.uwy == choices["uwy"]
        evidence = [html.Span(row.uwy, className="da-uwy-year")]
        if block.show_ratio:
            ratio_text = format_value(row.ratio, "percent")
            ratio_children = [html.Span(ratio_text, className="da-ratio-value")]
            if not is_missing(row.ratio):
                position = 100 * min(1, max(0, float(row.ratio)))
                ratio_children.append(
                    html.Span(
                        html.Span(
                            className="da-ratio-dot", style={"left": f"{position:g}%"}
                        ),
                        className="da-ratio-track",
                        **{"aria-hidden": "true"},
                    )
                )
            evidence.append(
                html.Span(ratio_children, className="da-uwy-ratio", title=ratio_text)
            )
        evidence.append(
            html.Strong(
                _compact_amount(row.primary_value),
                className="da-uwy-amount da-amount-badge",
                title=format_value(row.primary_value, "amount"),
                style={
                    "--da-bubble-size": f"{math.sqrt(44**2 + (58**2 - 44**2) * (0 if is_missing(row.primary_value) else abs(float(row.primary_value)) / magnitude)):.3f}px"
                },
            )
        )
        evidence.append(_sparkline(row.development, block.first_sparkline_label))
        if block.second_sparkline_label:
            evidence.append(
                _sparkline(row.secondary_development, block.second_sparkline_label)
            )
        buttons.append(
            html.Button(
                evidence,
                id=ViewAIO.ids.row(block.id, row.uwy),
                n_clicks=0,
                className="da-uwy-row" + (" is-selected" if active else ""),
                **{
                    "data-uwy": row.uwy,
                    "aria-pressed": "true" if active else "false",
                    "aria-label": f"UWY {row.uwy}, {block.primary_label} {format_value(row.primary_value, 'amount')}"
                    + (
                        f", selected loss ratio {format_value(row.ratio, 'percent')}"
                        if block.show_ratio
                        else ""
                    ),
                },
            )
        )
    layout = html.Div(
        [
            html.Div(body, className="da-tracker-plot"),
            html.Div(
                [
                    html.H3("Underwriting years"),
                    html.Div(
                        [html.Span(label) for label in headings],
                        className="da-navigator-head",
                    ),
                    *buttons,
                ],
                className="da-navigator",
                style={"--da-navigator-columns": " ".join(columns)},
                **{"aria-label": block.title + " underwriting years"},
            ),
        ],
        className="da-tracker-layout",
    )
    selected_row = next(row for row in result.rows if row.uwy == choices["uwy"])
    summary = [
        html.Strong(f"UWY {selected_row.uwy}"),
        html.Span(
            f"{block.primary_label}: {format_value(selected_row.primary_value, 'amount')}"
        ),
    ]
    if block.show_ratio:
        summary.append(
            html.Span(f"Selected LR: {format_value(selected_row.ratio, 'percent')}")
        )
    return html.Div(
        [html.Div(summary, id=ViewAIO.ids.summary(block.id), className="da-tracker-summary"), layout],
        className="da-view-content",
    )


def tracker_update(body, previous_signature, wrapped):
    """Target mounted components only when all other rendered tracker evidence matches."""
    summary, layout = body.children
    plot, navigator = layout.children
    (card,) = plot.children
    if getattr(card, "className", None) != "da-card da-plot-card":
        return None, ""
    *titles, frame = card.children
    graph = frame.children
    if not isinstance(graph, dcc.Graph):
        return None, ""

    header, columns, *buttons = navigator.children
    selected_props = ("className", "aria-pressed")
    row_props = []
    for button in buttons:
        props = button.to_plotly_json()["props"]
        row_props.append(
            {k: v for k, v in props.items() if k not in (*selected_props, "n_clicks")}
        )
    # A provider can change its rows even on a UWY switch. Replace the full
    # result if any evidence other than the chart and selection has changed.
    unchanged = [
        wrapped,
        titles,
        frame.className,
        {k: v for k, v in graph.to_plotly_json()["props"].items() if k != "figure"},
        navigator.style,
        header,
        columns,
        row_props,
    ]
    signature = sha256(to_json_plotly(unchanged).encode()).hexdigest()
    if signature != previous_signature:
        return None, signature

    return [
        (graph.id, {"figure": graph.figure}),
        (summary.id, {"children": summary.children}),
        *(
            (button.id, {prop: getattr(button, prop) for prop in selected_props})
            for button in buttons
        ),
    ], signature
