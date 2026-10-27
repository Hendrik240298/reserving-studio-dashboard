"""Small, serialisable building blocks for static dashboard pages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping, Sequence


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
    """A data-table column and its display format."""

    key: str
    label: str
    value_format: ValueFormat = "text"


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
    """Plain explanatory text rendered with template autoescaping."""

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
class Control:
    """A browser control that can participate in a dashboard state binding."""

    label: str
    options: Sequence[str]
    selected: str
    key: str | None = None


@dataclass(frozen=True)
class ControlBar:
    """A row of selectors used by a dashboard tab."""

    controls: Sequence[Control]
    kind: str = field(init=False, default="control_bar")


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


@dataclass(frozen=True)
class TrackerFigureState:
    """One precomputed Plotly figure selected by a tracker control state."""

    key: str
    figure: Any
    trace_indices: Mapping[str, int]


@dataclass(frozen=True)
class TrackerPanel:
    """A self-contained interactive tracker with controls, plot, and UWY navigator."""

    id: str
    title: str
    rows: Sequence[TrackerRow]
    controls: Sequence[Control]
    figure_state_controls: Sequence[str]
    figure_states: Sequence[TrackerFigureState]
    default_figure_state: str
    description: str | None = None
    show_ratio: bool = True
    primary_label: str = "Incurred"
    first_sparkline_label: str = "Development"
    second_sparkline_label: str | None = None
    kind: str = field(init=False, default="tracker_panel")


Block = MetricGrid | PlotlyFigure | DataTable | TextBlock | KeyValueList | ControlBar | Grid | TrackerPanel


@dataclass(frozen=True)
class DashboardPage:
    """A complete static dashboard page assembled from reusable blocks."""

    title: str
    metadata: Sequence[tuple[str, str]]
    blocks: Sequence[Block]
    subtitle: str | None = None


@dataclass(frozen=True)
class DashboardTab:
    """A sidebar destination containing reusable presentation blocks."""

    id: str
    label: str
    title: str
    description: str
    blocks: Sequence[Block]


@dataclass(frozen=True)
class StaticDashboard:
    """A standalone dashboard with the same sidebar-and-tab shape as production."""

    title: str
    segment: str
    tabs: Sequence[DashboardTab]
    brand: str = "reserving-studio"
    footer: str | None = None
