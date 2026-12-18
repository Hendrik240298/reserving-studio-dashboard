"""Data-fed analytical defaults; providers own all numerical/model semantics.

Dataclasses are shallowly frozen. Providers and their nested inputs must remain
read-only after application construction. The builder copies display sequences;
no denominators, aggregation, reference curves or uncertainty are inferred.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from html import escape
from itertools import groupby, pairwise
from numbers import Real

import pandas as pd
import plotly.graph_objects as go

from .blocks import PlotlyFigure, TrackerRow
from .model import (
    Choice,
    TableSurface,
    View,
    ViewResult,
    validate_choices,
    validate_evidence,
)


def triangle(
    table,
    *,
    amount_scale=1.0,
    amount_unit="",
    color_scale=None,
    number_decimals=None,
    unavailable_cells=(),
    cell_details=None,
) -> TableSurface:
    """Chronological evidence with display-only scaling, precision and colors.

    ``color_scale='column'`` compares observed numeric values within each age.
    ``number_decimals`` affects number columns only; other formats stay unchanged.
    ``unavailable_cells`` is a tuple of (UWY, age) string coordinates for observed
    but missing derived values, e.g. a ratio with a zero denominator. These show
    an em dash; undeclared missing cells must still form a trailing future region.
    ``cell_details`` maps observed (UWY, age) string coordinates to DataTables.
    """
    surface = TableSurface(
        table,
        triangular=True,
        amount_scale=amount_scale,
        amount_unit=amount_unit,
        color_scale=color_scale,
        number_decimals=number_decimals,
        unavailable_cells=unavailable_cells,
        cell_details=cell_details,
    )
    validate_evidence(surface)
    return surface


@dataclass(frozen=True)
class TrackerSeries:
    """One supplied cohort; nonempty histories align with TrackerData.ages."""

    uwy: str
    values: Sequence[float | None]
    primary_value: float | None
    ratio: float | None = None
    development: Sequence[float | None] = ()
    secondary_development: Sequence[float | None] = ()


@dataclass(frozen=True)
class TrackerData:
    """Prepared observations, optional reference and paired uncertainty bounds.

    Ages are positive, finite and strictly ascending. All nonempty vectors have
    the same length as ages; missing observations become None, never zero.
    """

    ages: Sequence[float]
    series: Sequence[TrackerSeries]
    y_label: str
    y_format: str = ""
    reference: Sequence[float | None] = ()
    reference_label: str = "Reference"
    lower: Sequence[float | None] = ()
    upper: Sequence[float | None] = ()
    band_label: str = "Uncertainty"
    x_label: str = "Development age"


def _number(value, *, percent=False):
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    try:
        if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
            raise ValueError()
        value = float(value)
        if math.isnan(value):
            return None
        if not math.isfinite(value) or (percent and not math.isfinite(value * 100)):
            raise ValueError()
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(
            "Tracker numeric evidence must be finite, nonboolean or missing"
        ) from exc
    return value


def _vector(values, *, length=None, optional=False, percent=False):
    try:
        if isinstance(values, (str, bytes, Mapping)):
            raise ValueError()
        result = tuple(_number(v, percent=percent) for v in values)
        if (
            length is not None
            and len(result) != length
            and not (optional and not result)
        ):
            raise ValueError()
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Tracker sequences must align with ages and contain numeric evidence"
        ) from exc
    return result


def _prepared(data, years):
    if not isinstance(data, TrackerData):
        raise ValueError("Provider must return TrackerData")
    if any(
        type(v) is not str
        for v in (
            data.y_label,
            data.y_format,
            data.reference_label,
            data.band_label,
            data.x_label,
        )
    ):
        raise ValueError("Tracker labels and y_format must be strings")
    ages = _vector(data.ages)
    if (
        not ages
        or any(v is None or v <= 0 for v in ages)
        or any(a >= b for a, b in pairwise(ages))
    ):
        raise ValueError("Tracker ages must be strictly ascending, positive and finite")
    try:
        series = tuple(data.series)
    except TypeError as exc:
        raise ValueError("Tracker series must contain TrackerSeries") from exc
    if any(not isinstance(s, TrackerSeries) or type(s.uwy) is not str for s in series):
        raise ValueError("Tracker series require string UWYs and TrackerSeries")
    if len(series) != len(years) or {s.uwy for s in series} != set(years):
        raise ValueError("Tracker cohorts must match years exactly once")
    percent = "%" in data.y_format or data.y_format.endswith("p")
    cohorts = tuple(
        replace(
            s,
            values=_vector(s.values, length=len(ages), percent=percent),
            primary_value=_number(s.primary_value),
            ratio=_number(s.ratio, percent=True),
            development=_vector(s.development, length=len(ages), optional=True),
            secondary_development=_vector(
                s.secondary_development, length=len(ages), optional=True
            ),
        )
        for s in series
    )
    lower, upper = (
        _vector(values, length=len(ages), optional=True, percent=percent)
        for values in (data.lower, data.upper)
    )
    if bool(lower) != bool(upper):
        raise ValueError("Uncertainty needs both lower and upper bounds")
    for low, high in zip(lower, upper, strict=True):
        if (low is None) != (high is None) or (
            low is not None and (low > high or not math.isfinite(high - low))
        ):
            raise ValueError(
                "Uncertainty bounds must have matching gaps and finite nonnegative width"
            )
    return replace(
        data,
        ages=ages,
        series=cohorts,
        lower=lower,
        upper=upper,
        reference=_vector(
            data.reference, length=len(ages), optional=True, percent=percent
        ),
    )


def development_tracker(
    id: str,
    title: str,
    provider: Callable[[dict[str, str], dict], TrackerData],
    *,
    years: Sequence[str],
    default_year: str | None = None,
    controls: Sequence[Choice] = (),
    primary_label: str = "Amount · EUR",
    show_ratio: bool = True,
    first_sparkline_label: str = "Development",
    second_sparkline_label: str | None = None,
) -> View:
    """Bind an ordinary prepared-data function to the existing View lifecycle.

    ``years`` defines navigator order and its first item is the default selection.
    Custom figures remain available through PlotlyFigure and View directly.
    """
    if not callable(provider):
        raise ValueError("provider must be callable")
    if isinstance(years, (str, bytes)) or not isinstance(years, Sequence):
        raise ValueError("years must be a sequence of unique nonempty strings")
    years = tuple(years)
    if (
        not years
        or any(type(year) is not str or not year for year in years)
        or len(set(years)) != len(years)
    ):
        raise ValueError("years must be unique nonempty strings")
    default_year = years[0] if default_year is None else default_year
    if type(default_year) is not str or default_year not in years:
        raise ValueError("default_year must be one of years")
    if any(not isinstance(c, Choice) for c in controls):
        raise ValueError("controls must contain Choice definitions")
    controls = tuple(replace(c, options=tuple(c.options)) for c in controls)

    def prepare(choices, context):
        choices = validate_choices(view, choices)
        data = _prepared(provider(choices, context), years)
        cohorts = {item.uwy: item for item in data.series}
        figure = go.Figure()
        rows, indices = [], {}
        hover = (
            "Development age: %{x}<br>"
            + escape(data.y_label)
            + ": %{y"
            + (":" + data.y_format if data.y_format else "")
            + "}<extra>%{fullData.name}</extra>"
        )
        band_shown = False
        # Plotly fill can bridge NaNs even with connectgaps=False. Separate runs.
        for observed, group in groupby(
            range(len(data.lower)), key=lambda i: data.lower[i] is not None
        ):
            if not observed:
                continue
            run = tuple(group)
            x = [data.ages[i] for i in run]
            figure.add_trace(
                go.Scatter(
                    x=x,
                    y=[data.lower[i] for i in run],
                    line={"width": 0},
                    mode="lines",
                    legendgroup="uncertainty",
                    showlegend=False,
                    connectgaps=False,
                    hoverinfo="skip",
                )
            )
            figure.add_trace(
                go.Scatter(
                    x=x,
                    y=[data.upper[i] for i in run],
                    line={"width": 0},
                    mode="lines",
                    legendgroup="uncertainty",
                    fill="tonexty",
                    fillcolor="rgba(82,103,120,0.18)",
                    name=escape(data.band_label),
                    showlegend=not band_shown,
                    connectgaps=False,
                    hovertemplate=hover,
                )
            )
            band_shown = True
        if len(data.reference):
            figure.add_trace(
                go.Scatter(
                    x=list(data.ages),
                    y=list(data.reference),
                    name=escape(data.reference_label),
                    mode="lines",
                    line={"color": "#475569", "dash": "dash", "width": 2},
                    showlegend=True,
                    connectgaps=False,
                    hovertemplate=hover,
                )
            )
        for year in years:
            item = cohorts[year]
            indices[year] = len(figure.data)
            figure.add_trace(
                go.Scatter(
                    x=list(data.ages),
                    y=list(item.values),
                    name=escape(year),
                    mode="lines+markers",
                    connectgaps=False,
                    showlegend=False,
                    hovertemplate=hover,
                )
            )
            rows.append(
                TrackerRow(
                    uwy=year,
                    primary_value=item.primary_value,
                    ratio=item.ratio,
                    development=tuple(item.development),
                    secondary_development=tuple(item.secondary_development),
                )
            )
        figure.update_layout(
            yaxis={"title": escape(data.y_label), "tickformat": data.y_format},
            xaxis={"title": escape(data.x_label)},
        )
        return ViewResult(
            blocks=(PlotlyFigure("development", title, figure),),
            rows=tuple(rows),
            trace_indices=indices,
        )

    view = View(
        id=id,
        title=title,
        provider=prepare,
        controls=(Choice("uwy", "Underwriting Year", years, default_year), *controls),
        primary_label=primary_label,
        show_ratio=show_ratio,
        first_sparkline_label=first_sparkline_label,
        second_sparkline_label=second_sparkline_label,
    )
    validate_evidence(view)
    return view
