"""Thin recursive adapter over native Panel layouts and finite bindings."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from html import escape
from itertools import product
from numbers import Real
from pathlib import Path

import pandas as pd
import panel as pn
import plotly.graph_objects as go
from dashboard.blocks import (
    Control,
    DataTable,
    Grid,
    KeyValueList,
    MetricGrid,
    PlotlyFigure,
    StaticDashboard,
    TableColumn,
    TextBlock,
    TrackerPanel,
)

from .navigator import build_uwy_navigator

CSS = Path(__file__).with_name("styles.css").read_text()


@dataclass(frozen=True)
class TableViews:
    """A finite analytical table task: selectors choose prepared tables."""

    id: str
    title: str
    controls: Sequence[Control]
    tables: Mapping[tuple[str, ...], DataTable]
    triangular: bool = False
    amount_scale: float = 1.0
    amount_unit: str = ""


def _table_views(block):
    selectors = [
        pn.widgets.Select(
            label=control.label,
            options=list(control.options),
            value=control.selected,
            width=230,
            stylesheets=[CSS],
            css_classes=["pd-control"],
        )
        for control in block.controls
    ]
    return pn.Column(
        _html(f"<h2>{escape(block.title)}</h2>"),
        pn.FlexBox(
            *selectors,
            flex_wrap="wrap",
            gap="12px",
            sizing_mode="stretch_width",
            stylesheets=[CSS],
            css_classes=["pd-control-bar"],
        ),
        pn.panel(
            pn.bind(
                lambda *values: (
                    _card(
                        block.tables[tuple(values)].title,
                        _development_table(
                            block.tables[tuple(values)],
                            block.amount_scale,
                            block.amount_unit,
                        ),
                    )
                    if block.triangular
                    else render_block(block.tables[tuple(values)])
                ),
                *selectors,
            )
        ),
        sizing_mode="stretch_width",
        margin=0,
    )


@dataclass(frozen=True)
class TriangleTable:
    """Only two prepared triangle views; deliberately not a generic widget system."""

    id: str
    title: str
    incremental: DataTable
    cumulative: DataTable
    selected: str = "Incremental"


def _triangle(block):
    selector = pn.widgets.Select(
        label="Triangle view",
        options=["Incremental", "Cumulative"],
        value=block.selected,
        width=210,
        stylesheets=[CSS],
        css_classes=["pd-control"],
    )
    variants = {"Incremental": block.incremental, "Cumulative": block.cumulative}
    return _card(
        block.title,
        selector,
        pn.panel(pn.bind(lambda selected: render_block(variants[selected]), selector)),
    )


def _html(text, **kwargs):
    return pn.pane.HTML(text, stylesheets=[CSS], sizing_mode="stretch_width", **kwargs)


def _format(value, kind="text"):
    if value is None or bool(pd.isna(value)):
        return "—"
    if kind == "percent":
        return f"{value:.1%}"
    if kind == "amount":
        return f"{value:,.0f}"
    if kind == "number":
        return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
    return str(value)


# Small, local DOM sorting only. All analytical selectors still use Panel bindings.
TABLE_SORT = """
const th=this.closest('th'),table=th.closest('table'),i=th.cellIndex;
const ascending=th.getAttribute('aria-sort')!=='ascending';
const rows=Array.from(table.tBodies[0].rows), numeric=th.dataset.kind!=='text';
rows.sort((a,b)=>{const x=a.cells[i].dataset.value,y=b.cells[i].dataset.value;
if(x==='')return y===''?0:1;if(y==='')return -1;
const order=numeric?Number(x)-Number(y):x.localeCompare(y);
return ascending?order:-order;});
for(const heading of table.tHead.rows[0].cells)heading.setAttribute('aria-sort','none');
th.setAttribute('aria-sort',ascending?'ascending':'descending');
for(const row of rows)table.tBodies[0].appendChild(row);
""".strip()


def _table(block):
    headings = "".join(
        f'<th scope="col" aria-sort="none" data-kind="{escape(column.value_format)}">'
        f'<button type="button" onclick="{escape(TABLE_SORT, quote=True)}">'
        f'{escape(column.label)}<span class="pd-sort" aria-hidden="true"></span></button></th>'
        for column in block.columns
    )
    rows = []
    for row in block.rows:
        cells = []
        for column in block.columns:
            value = row.get(column.key)
            unknown = value is None or bool(pd.isna(value))
            sort_value = "" if unknown else str(value)
            cells.append(
                f'<td data-value="{escape(sort_value, quote=True)}" '
                f'class="{("pd-numeric" if column.value_format != "text" else "")}">'
                f"{escape(_format(value, column.value_format))}</td>"
            )
        rows.append("<tr>" + "".join(cells) + "</tr>")
    if not rows:
        rows.append(
            f'<tr><td colspan="{len(block.columns)}">No prepared rows available.</td></tr>'
        )
    return _html(
        f'<div class="pd-table-scroll"><table aria-label="{escape(block.title, quote=True)}">'
        f"<thead><tr>{headings}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>",
        css_classes=["pd-table"],
        margin=(8, 0),
    )


def _development_table(block, amount_scale, amount_unit):
    """Chronological development evidence; presentation scaling never edits data."""
    headings = "".join(
        f'<th scope="col">{escape(column.label)}</th>' for column in block.columns
    )
    rows = []
    for row in block.rows:
        cells = [
            f'<th scope="row">{escape(_format(row.get(block.columns[0].key)))}</th>'
        ]
        for column in block.columns[1:]:
            value = row.get(column.key)
            if value is None or bool(pd.isna(value)):
                cells.append(
                    '<td class="pd-future" data-value="" aria-label="Unobserved"></td>'
                )
            else:
                display = (
                    f"{value / (Decimal(str(amount_scale)) if isinstance(value, Decimal) else amount_scale):,.2f}"
                    if column.value_format == "amount" and amount_scale != 1
                    else _format(value, column.value_format)
                )
                cells.append(
                    f'<td class="pd-numeric" data-value="{escape(str(value), quote=True)}" '
                    f'title="{escape(_format(value, column.value_format), quote=True)}">'
                    f"{escape(display)}</td>"
                )
        rows.append(f"<tr>{''.join(cells)}</tr>")
    minimum_width = 64 + 72 * (len(block.columns) - 1)
    return _html(
        '<div class="pd-triangle-caption">Development · months'
        f"<span>{escape(amount_unit)}</span></div>"
        '<div class="pd-triangle-scroll" tabindex="0" role="region" '
        f'aria-label="{escape(block.title, quote=True)} — scrollable development triangle">'
        f'<table class="pd-development-table" aria-label="{escape(block.title, quote=True)}" '
        f'style="min-width:{minimum_width}px"><thead><tr>{headings}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>",
        css_classes=["pd-triangle"],
        margin=(8, 0),
    )


def _validate_development_table(table, component, amount_scale):
    columns = table.columns
    if (
        len(columns) < 2
        or columns[0].key != "uwy"
        or columns[0].value_format != "text"
        or any(
            not isinstance(c.key, str)
            or not re.fullmatch(r"[1-9][0-9]*", c.key)
            or c.value_format not in {"amount", "number", "percent"}
            for c in columns[1:]
        )
    ):
        raise ValueError(
            f"{component}: triangle requires UWY and numeric development ages"
        )
    ages = [int(c.key) for c in columns[1:]]
    if ages != sorted(set(ages)):
        raise ValueError(f"{component}: development ages must be unique and increasing")
    years = [row.get("uwy") for row in table.rows]
    if any(not isinstance(year, str) for year in years) or years != sorted(set(years)):
        raise ValueError(f"{component}: UWYs must be unique and chronological")
    for row in table.rows:
        missing = False
        for column in columns[1:]:
            value = row.get(column.key)
            if value is None or bool(pd.isna(value)):
                missing = True
            elif missing:
                raise ValueError(
                    f"{component}: triangle observations require a contiguous prefix"
                )
            elif column.value_format == "amount":
                scaled = value / (
                    Decimal(str(amount_scale))
                    if isinstance(value, Decimal)
                    else amount_scale
                )
                finite = (
                    scaled.is_finite()
                    if isinstance(scaled, Decimal)
                    else math.isfinite(scaled)
                )
                if not finite:
                    raise ValueError(f"{component}: scaled amounts must remain finite")


def _styled_figure(figure, height: int | None = 440):
    figure = go.Figure(figure)
    figure.update_layout(
        height=height,
        autosize=True,
        width=None,
        font={"family": "Segoe UI, Arial, sans-serif", "size": 12, "color": "#334b5a"},
        paper_bgcolor="white",
        plot_bgcolor="white",
        colorway=[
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
        ],
        # Keep the always-visible toolbar and its keyboard ring outside the paper.
        margin={"t": 40, "r": 24, "b": 56, "l": 68},
    )
    return figure


def _legend_below_evidence(figure):
    if figure.layout.showlegend is not False and any(
        trace.type in {"scatter", "scattergl"} and trace.showlegend is not False
        for trace in figure.data
    ):
        # Reserve actual legend space, outside the paper area. Container-based
        # positioning avoids a paper-fraction offset growing with 4K plot height.
        figure.update_layout(
            margin={"b": 180},
            legend={
                "orientation": "h",
                "x": 0.02,
                "xref": "container",
                "xanchor": "left",
                "y": 0.02,
                "yref": "container",
                "yanchor": "bottom",
                "maxheight": 0.3,
            },
        )
    return figure


def _plot(figure):
    figure = _legend_below_evidence(_styled_figure(figure, height=None))
    return pn.pane.Plotly(
        figure,
        aspect_ratio=2.8,
        min_height=440,
        sizing_mode="scale_width",
        stylesheets=[CSS],
        config={
            "responsive": True,
            "displaylogo": False,
            "displayModeBar": True,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
        },
    )


def _card(title, *content, description=None):
    pieces = [_html(f"<h2>{escape(title)}</h2>")]
    if description:
        pieces.append(_html(f"<p>{escape(description)}</p>", css_classes=["pd-note"]))
    return pn.Column(
        *pieces,
        *content,
        sizing_mode="stretch_width",
        stylesheets=[CSS],
        css_classes=["pd-card"],
        margin=(8, 0),
    )


def _state_key(keys, values):
    return "|".join(f"{key}={values[key]}" for key in keys)


def _validate_tracker(block):
    controls = {c.key: c for c in block.controls}
    keys = list(block.figure_state_controls)
    if (
        len(controls) != len(block.controls)
        or None in controls
        or "uwy" not in controls
        or len(set(keys)) != len(keys)
        or "uwy" in keys
        or set(controls) != {"uwy", *keys}
        or any(
            not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", key)
            for key in controls
        )
    ):
        raise ValueError(
            f"{block.id}: tracker control keys must be unique and cover UWY and figure state"
        )
    for control in block.controls:
        if (
            not control.options
            or any(not isinstance(option, str) for option in control.options)
            or not isinstance(control.selected, str)
            or len(set(control.options)) != len(control.options)
            or control.selected not in control.options
        ):
            raise ValueError(
                f"{block.id}: invalid options/selection for control {control.key}"
            )
    years = [row.uwy for row in block.rows]
    if (
        not years
        or any(not isinstance(year, str) for year in years)
        or len(set(years)) != len(years)
        or set(years) != set(controls["uwy"].options)
    ):
        raise ValueError(f"{block.id}: UWY rows must uniquely match selector options")
    selected = [row.uwy for row in block.rows if row.selected]
    if selected != [controls["uwy"].selected]:
        raise ValueError(f"{block.id}: UWY selected row and control must agree")
    generated = [
        _state_key(keys, dict(zip(keys, values)))
        for values in product(*(controls[key].options for key in keys))
    ]
    if len(set(generated)) != len(generated):
        raise ValueError(
            f"{block.id}: tracker control combinations collide in state keys"
        )
    expected = set(generated)
    actual = [state.key for state in block.figure_states]
    if len(set(actual)) != len(actual) or set(actual) != expected:
        raise ValueError(
            f"{block.id}: figure states must uniquely cover every control combination"
        )
    initial = _state_key(keys, {c.key: c.selected for c in block.controls})
    if block.default_figure_state != initial:
        raise ValueError(
            f"{block.id}: default figure state must match selected controls"
        )
    for state in block.figure_states:
        figure = go.Figure(state.figure)
        indices = list(state.trace_indices.values())
        if (
            set(state.trace_indices) != set(years)
            or len(set(indices)) != len(indices)
            or any(
                type(index) is not int or index < 0 or index >= len(figure.data)
                for index in indices
            )
        ):
            raise ValueError(
                f"{block.id}: invalid UWY trace mapping in state {state.key}"
            )
        if any(
            figure.data[index].type not in {"scatter", "scattergl"} for index in indices
        ):
            raise ValueError(
                f"{block.id}: mapped UWY traces must be 2D Scatter/Scattergl in state {state.key}"
            )


def _tracker(block):
    selectors = {
        c.key: pn.widgets.Select(
            label=c.label,
            options=list(c.options),
            value=c.selected,
            width=230,
            stylesheets=[CSS],
            css_classes=["pd-control"],
        )
        for c in block.controls
    }
    states = {state.key: state for state in block.figure_states}

    def selected_plot(**values):
        state = states[_state_key(block.figure_state_controls, values)]
        figure = go.Figure(state.figure)
        for year, index in state.trace_indices.items():
            figure.data[index].opacity = 1 if year == values["uwy"] else 0.85
            figure.data[index].line.width = 3 if year == values["uwy"] else 1
            color = "#16835b" if year == values["uwy"] else "#526778"
            figure.data[index].line.color = color
            figure.data[index].marker.color = color
        # Returning the Figure lets Panel update one persistent Plotly model;
        # returning fresh Plotly panes can race disposal during rapid switching.
        return _legend_below_evidence(_styled_figure(figure, height=None))

    navigator = build_uwy_navigator(block, selectors["uwy"], stylesheet=CSS)
    reference = go.Figure(block.figure_states[0].figure)
    coordinates = reference.data[
        next(iter(block.figure_states[0].trace_indices.values()))
    ].x
    periods = tuple(coordinates) if coordinates is not None else ()
    evidence = []
    if periods and all(len(row.development) == len(periods) for row in block.rows):
        title = f"{block.first_sparkline_label} · %"
        known = DataTable(
            f"{block.id}-known-values",
            title,
            [
                TableColumn("uwy", "UWY"),
                *[
                    TableColumn(str(index), str(period), "percent")
                    for index, period in enumerate(periods)
                ],
            ],
            [
                {
                    "uwy": row.uwy,
                    **{
                        str(index): value for index, value in enumerate(row.development)
                    },
                }
                for row in block.rows
            ],
        )
        evidence.append(_card(title, _table(known)))
    sidebar = pn.Column(
        navigator,
        *evidence,
        min_width=360,
        sizing_mode="stretch_width",
        margin=(8, 0),
        styles={"flex": "0 1 clamp(360px, 28vw, 600px)"},
        stylesheets=[CSS],
        css_classes=["pd-uwy-panel"],
    )
    chart = _card(
        block.title,
        pn.panel(
            pn.bind(selected_plot, **selectors),
            sizing_mode="stretch_both",
            min_height=520,
            stylesheets=[CSS],
            config={"responsive": True, "displaylogo": False, "displayModeBar": True},
        ),
    )
    chart.styles = {"flex": "1 1 500px"}
    chart.sizing_mode = "stretch_both"
    chart.min_width = 300
    chart.css_classes = ["pd-card", "pd-tracker-chart"]
    return pn.Column(
        pn.FlexBox(
            *selectors.values(),
            flex_wrap="wrap",
            sizing_mode="stretch_width",
            gap="12px",
            stylesheets=[CSS],
            css_classes=["pd-control-bar"],
            margin=(0, 0, 8, 0),
        ),
        pn.FlexBox(
            chart, sidebar, flex_wrap="wrap", gap="16px", sizing_mode="stretch_width"
        ),
        *(
            [_html(f"<p>{escape(block.description)}</p>", css_classes=["pd-note"])]
            if block.description
            else []
        ),
        sizing_mode="stretch_width",
        margin=0,
    )


def render_block(block):
    for kind, render in (
        (TableViews, _table_views),
        (TriangleTable, _triangle),
        (TrackerPanel, _tracker),
    ):
        if isinstance(block, kind):
            scope = render(block)
            scope._pd_analytical_scope = block.id
            scope.css_classes = [
                *scope.css_classes,
                "pd-analytical-scope",
                f"pd-scope-{block.id}",
            ]
            return scope
    if isinstance(block, Grid):
        children = [
            pn.Column(
                render_block(child),
                sizing_mode="stretch_width",
                min_width=360,
                styles={"flex": f"{weight} 1 0%", "min-width": "360px"},
            )
            for child, weight in zip(block.blocks, block.column_percentages)
        ]
        return pn.FlexBox(
            *children,
            flex_wrap="wrap",
            sizing_mode="stretch_width",
            gap="12px",
            align_items="stretch" if block.equal_height else "flex-start",
        )
    if isinstance(block, MetricGrid):
        return pn.FlexBox(
            *[
                _html(
                    f'<div class="pd-metric"><small>{escape(metric.label)}</small>'
                    f"<strong>{escape(_format(metric.value, metric.value_format))}</strong>"
                    f"<small>{escape(metric.detail or '')}</small></div>",
                    css_classes=["pd-card"],
                    min_width=200,
                    styles={"flex": "1 1 200px"},
                )
                for metric in block.metrics
            ],
            flex_wrap="wrap",
            sizing_mode="stretch_width",
            gap="12px",
        )
    if isinstance(block, TextBlock):
        return _card(
            block.title,
            _html(
                "".join(f"<p>{escape(p)}</p>" for p in block.paragraphs),
                css_classes=["pd-note"],
            ),
        )
    if isinstance(block, KeyValueList):
        values = "".join(
            f"<div><dt>{escape(k)}</dt><dd>{escape(_format(v))}</dd></div>"
            for k, v in block.values
        )
        return _card(
            block.title, _html(f"<dl>{values}</dl>", css_classes=["pd-context"])
        )
    if isinstance(block, PlotlyFigure):
        return _card(block.title, _plot(block.figure), description=block.description)
    if isinstance(block, DataTable):
        return _card(block.title, _table(block), description=block.description)
    raise TypeError(f"Unsupported Panel block: {type(block).__name__}")


def validate_dashboard(definition):
    """Fail before initializing views, including recursively nested content."""
    seen = set()

    def identifier(value):
        if not isinstance(value, str) or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_-]*", value
        ):
            raise ValueError(f"Invalid identifier: {value!r}")
        if value in seen:
            raise ValueError(f"Duplicate identifier: {value}")
        seen.add(value)

    def walk(block):
        if isinstance(block, TableViews):
            identifier(block.id)
            if type(block.triangular) is not bool:
                raise ValueError(f"{block.id}: triangular flag must be a boolean")
            if block.triangular:
                if (
                    isinstance(block.amount_scale, bool)
                    or not isinstance(block.amount_scale, Real)
                    or not math.isfinite(block.amount_scale)
                    or block.amount_scale <= 0
                ):
                    raise ValueError(
                        f"{block.id}: triangle amount scale must be positive and finite"
                    )
                if not isinstance(block.amount_unit, str):
                    raise ValueError(f"{block.id}: triangle amount unit must be text")
            keys = [control.key for control in block.controls]
            labels = [control.label for control in block.controls]
            if (
                not keys
                or len(set(keys)) != len(keys)
                or len(set(labels)) != len(labels)
                or any(
                    not isinstance(key, str)
                    or not re.fullmatch(r"[a-z][a-z0-9_]*", key)
                    for key in keys
                )
            ):
                raise ValueError(
                    f"{block.id}: table control keys/labels must be unique and valid"
                )
            for control in block.controls:
                if (
                    not control.options
                    or len(set(control.options)) != len(control.options)
                    or control.selected not in control.options
                    or any(not isinstance(option, str) for option in control.options)
                ):
                    raise ValueError(
                        f"{block.id}: invalid options/selection for {control.key}"
                    )
            expected = set(product(*(control.options for control in block.controls)))
            if not isinstance(block.tables, Mapping) or set(block.tables) != expected:
                raise ValueError(
                    f"{block.id}: prepared tables must cover every control combination"
                )
            for table in block.tables.values():
                if not isinstance(table, DataTable):
                    raise TypeError(
                        f"{block.id}: every prepared view must be a DataTable"
                    )
                walk(table)
                if block.triangular:
                    _validate_development_table(table, block.id, block.amount_scale)
        elif isinstance(block, TriangleTable):
            identifier(block.id)
            if block.selected not in {"Incremental", "Cumulative"}:
                raise ValueError(f"{block.id}: triangle selected view is invalid")
            if (
                not isinstance(block.incremental, DataTable)
                or not isinstance(block.cumulative, DataTable)
                or block.incremental.columns != block.cumulative.columns
            ):
                raise ValueError(
                    f"{block.id}: triangle views must be tables with the same columns"
                )
            walk(block.incremental)
            walk(block.cumulative)
        elif isinstance(block, Grid):
            weights = block.column_percentages
            if (
                not block.blocks
                or len(weights) != len(block.blocks)
                or any(
                    not isinstance(w, (int, float)) or not math.isfinite(w) or w <= 0
                    for w in weights
                )
                or not math.isclose(sum(weights), 100)
            ):
                raise ValueError(
                    "Grid weights must be positive, total 100, and match its children"
                )
            for child in block.blocks:
                walk(child)
        elif isinstance(block, (PlotlyFigure, DataTable)):
            identifier(block.id)
            if isinstance(block, DataTable):
                keys = [c.key for c in block.columns]
                labels = [c.label for c in block.columns]
                if (
                    not keys
                    or len(set(keys)) != len(keys)
                    or len(set(labels)) != len(labels)
                ):
                    raise ValueError(
                        f"{block.id}: table column keys and labels must be unique and nonempty"
                    )
                for column in block.columns:
                    component = f"{block.id}: column {column.key!r}"
                    check_format(column.value_format, component)
                    for index, row in enumerate(block.rows):
                        check_value(
                            row.get(column.key),
                            column.value_format,
                            f"{component}, row {index}",
                        )
        elif isinstance(block, TrackerPanel):
            identifier(block.id)
            _validate_tracker(block)
            for row in block.rows:
                component = f"{block.id}: UWY {row.uwy}"
                check_value(row.primary_value, "amount", f"{component}, primary_value")
                if block.show_ratio:
                    check_value(row.ratio, "percent", f"{component}, ratio")
                for field in ("development", "secondary_development"):
                    for index, value in enumerate(getattr(row, field)):
                        check_value(value, "percent", f"{component}, {field}[{index}]")
        elif isinstance(block, MetricGrid):
            for metric in block.metrics:
                component = f"MetricGrid: metric {metric.label!r}"
                check_format(metric.value_format, component)
                check_value(metric.value, metric.value_format, component)
        elif not isinstance(block, (TextBlock, KeyValueList)):
            raise TypeError(f"Unsupported Panel block: {type(block).__name__}")

    def check_format(kind, component):
        if kind not in {"text", "number", "amount", "percent"}:
            raise ValueError(f"{component}: Unsupported value format: {kind!r}")

    def check_value(value, kind, component):
        if kind == "text" or value is None or value is pd.NA:
            return
        if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
            # Invalid prepared data uses the same ValueError contract as nonfinite data.
            raise ValueError(f"{component}: expected a finite numeric value or missing")  # noqa: TRY004
        if bool(pd.isna(value)):
            return
        finite = (
            value.is_finite() if isinstance(value, Decimal) else math.isfinite(value)
        )
        if not finite:
            raise ValueError(f"{component}: expected a finite numeric value or missing")

    if not isinstance(definition, StaticDashboard):
        raise TypeError("Expected StaticDashboard")
    if not definition.tabs:
        raise ValueError("Dashboard must contain at least one tab")
    for tab in definition.tabs:
        identifier(tab.id)
        for block in tab.blocks:
            walk(block)


def render_dashboard(definition: StaticDashboard):
    validate_dashboard(definition)
    pn.extension("plotly")
    pages = [
        pn.Column(
            _html(
                f"<h1>{escape(tab.title)}</h1>"
                + (f"<p>{escape(tab.description)}</p>" if tab.description else ""),
                css_classes=["pd-heading"],
                margin=(0, 0, 16, 0),
            ),
            *[render_block(block) for block in tab.blocks],
            sizing_mode="stretch_width",
            visible=index == 0,
        )
        for index, tab in enumerate(definition.tabs)
    ]
    tabs = pn.Tabs(
        *[(tab.label, page) for tab, page in zip(definition.tabs, pages)],
        dynamic=False,
        sizing_mode="stretch_width",
        stylesheets=[CSS],
        css_classes=["pd-pages"],
    )
    # Tabs hide inactive panes by opacity, but HTML descendants can explicitly
    # regain visibility and remain keyboard stops. Native visible=False uses
    # display:none for the entire subtree, including nested open shadow roots.
    for index, page in enumerate(pages):
        tabs.jslink(
            page, code={"active": f"target.visible = source.active === {index};"}
        )
    navigation = pn.widgets.RadioButtonGroup(
        label="Dashboard navigation",
        options=[tab.label for tab in definition.tabs],
        value=definition.tabs[0].label,
        orientation="vertical",
        sizing_mode="stretch_width",
        stylesheets=[CSS],
        css_classes=["pd-app-nav"],
        margin=0,
    )
    # Native model indices match the definition order. Navigation is browser-only,
    # not another analytical dimension in the precomputed snapshot cross-product.
    navigation.jslink(tabs, code={"value": "target.active = source.active;"})
    tabs.jslink(navigation, code={"active": "target.active = source.active;"})
    sidebar = pn.Column(
        _html(
            f'<div class="pd-brand">{escape(definition.brand)}</div>'
            f"<dl><dt>Segment</dt><dd>{escape(definition.segment)}</dd></dl>",
            css_classes=["pd-app-identity"],
            margin=0,
        ),
        navigation,
        _html('<p class="pd-badge">Synthetic comparison</p>', margin=0),
        sizing_mode="stretch_width",
        margin=0,
        stylesheets=[CSS],
        css_classes=["pd-app-sidebar"],
    )
    toggle = pn.widgets.Toggle(
        label="Navigation",
        value=True,
        width=44,
        height=44,
        margin=0,
        stylesheets=[CSS],
        css_classes=["pd-nav-toggle"],
    )
    toggle.jslink(sidebar, value="visible")
    # The shell edge persists; only its body is hidden. Native links keep the
    # reopen button and analytical state available in a standalone snapshot.
    edge = pn.Column(
        toggle,
        sidebar,
        width=224,
        margin=0,
        stylesheets=[CSS],
        css_classes=["pd-sidebar-edge"],
    )
    # Panel derives min_width from fixed width at model construction; update
    # both native constraints so collapse really releases analytical space.
    toggle.jslink(
        edge,
        code={"value": "target.width = target.min_width = source.active ? 224 : 52;"},
    )
    main = pn.Column(
        tabs,
        *(
            [_html(f"<p>{escape(definition.footer)}</p>", css_classes=["pd-note"])]
            if definition.footer
            else []
        ),
        min_width=300,
        sizing_mode="stretch_width",
        margin=(20, 32),
        styles={"flex": "1 1 500px", "position": "relative"},
        stylesheets=[CSS],
    )
    view = pn.Column(
        pn.FlexBox(
            edge,
            main,
            flex_wrap="wrap",
            align_items="flex-start",
            sizing_mode="stretch_width",
            stylesheets=[CSS],
            css_classes=["pd-shell"],
            margin=0,
        ),
        sizing_mode="stretch_width",
        margin=0,
        styles={"background": "#f2f5f7", "min-height": "100vh"},
        stylesheets=[CSS],
    )
    # Components own independent native State roots. Refresh complete local
    # snapshots, never bind every component to every selector on the page.
    scopes = tuple(
        node for node in view.select() if getattr(node, "_pd_analytical_scope", None)
    )
    view._pd_offline_scopes = scopes

    def refresh_snapshot(*values, callback, component):
        result = callback()
        if isinstance(result, go.Figure):
            # Units and axis labels must be included in every finite snapshot,
            # just like trace data; otherwise an absolute view can keep a
            # percentage axis when a delta-only layout patch is replayed.
            result.update_layout(uirevision=f"{component}:snapshot:{values!r}")
            # Plotly's pane suppresses identical data updates independently of
            # safe_embed. A snapshot revision forces complete native data
            # patches while keeping the Plotly model/DOM and trace IDs stable.
            for trace in result.data:
                trace.uirevision = f"{component}:snapshot:{values!r}"
        return result

    for scope in scopes:
        state_widgets = scope.select(pn.widgets.Select)
        for binding in scope.select(pn.param.ParamFunction):
            callback = binding.object
            binding.object = pn.bind(
                lambda *values, callback=callback, component=scope._pd_analytical_scope: (
                    refresh_snapshot(*values, callback=callback, component=component)
                ),
                *state_widgets,
            )
    return view
