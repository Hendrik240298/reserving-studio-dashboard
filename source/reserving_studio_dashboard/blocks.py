"""Small, serialisable building blocks for analytical dashboards."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

ValueFormat = Literal["text", "number", "amount", "percent"]


@dataclass(frozen=True)
class Metric:
    """A labelled value displayed in a dashboard metric grid."""

    label: str
    value: Any
    value_format: ValueFormat = "text"
    detail: str | None = None


@dataclass(frozen=True)
class MetricGrid:
    """A responsive group of headline metrics."""

    metrics: Sequence[Metric]
    kind: str = field(init=False, default="metric_grid")


@dataclass(frozen=True)
class PlotlyFigure:
    """A Plotly figure rendered with the embedded Plotly runtime."""

    id: str
    title: str
    figure: Any
    description: str | None = None
    style_policy: Literal["dashboard", "preserve"] = field(default="dashboard", kw_only=True)
    kind: str = field(init=False, default="plotly_figure")


@dataclass(frozen=True)
class TableColumn:
    """A data-table column, its display format, and optional record filter."""

    key: str
    label: str
    value_format: ValueFormat = "text"
    filter: Literal["values"] | None = field(default=None, kw_only=True)

    def __post_init__(self):
        if self.filter not in (None, "values"):
            raise ValueError(f"unknown table filter for {self.key!r}: {self.filter!r}")
        if self.filter == "values" and self.value_format != "text":
            raise ValueError(f"the values filter for {self.key!r} requires a text column")


@dataclass(frozen=True)
class DataTable:
    """A browser-sortable table containing serialisable row data."""

    id: str
    title: str
    columns: Sequence[TableColumn]
    rows: Sequence[Mapping[str, Any]]
    description: str | None = None
    kind: str = field(init=False, default="data_table")


@dataclass(frozen=True)
class TextBlock:
    """Plain explanatory text rendered as dashboard text."""

    title: str
    paragraphs: Sequence[str]
    kind: str = field(init=False, default="text")


@dataclass(frozen=True)
class KeyValueList:
    """A labelled list for configuration and metadata details."""

    title: str
    values: Sequence[tuple[str, str]]
    kind: str = field(init=False, default="key_value_list")


@dataclass(frozen=True)
class Grid:
    """A responsive row whose columns use explicit percentage-based weights."""

    blocks: Sequence[Any]
    column_percentages: Sequence[float]
    equal_height: bool = True
    kind: str = field(init=False, default="grid")


@dataclass(frozen=True)
class TrackerRow:
    """One underwriting-year entry in a tracker navigation sidebar."""

    uwy: str
    ratio: float | None
    primary_value: float | None
    development: Sequence[float]
    secondary_development: Sequence[float] = ()
    selected: bool = False
