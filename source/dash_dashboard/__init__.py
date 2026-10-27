"""Opinionated analytical blocks over Dash; no numerical model dependency."""

from dashboard.blocks import (
    DataTable,
    Grid,
    KeyValueList,
    Metric,
    MetricGrid,
    PlotlyFigure,
    TableColumn,
    TextBlock,
    TrackerRow,
)

from .analytical import TrackerData, TrackerSeries, development_tracker, triangle
from .model import (
    Calculation,
    Choice,
    Dashboard,
    NumberInput,
    Page,
    TableSurface,
    View,
    ViewResult,
)


def create_app(dashboard, *, calculation=None):
    """Build a Dash application without starting a server."""
    from .app import create_app as build

    return build(dashboard, calculation=calculation)


__all__ = [
    "TrackerData",
    "TrackerSeries",
    "development_tracker",
    "triangle",
    "Calculation",
    "Choice",
    "Dashboard",
    "NumberInput",
    "Page",
    "TableSurface",
    "View",
    "ViewResult",
    "create_app",
    "DataTable",
    "Grid",
    "KeyValueList",
    "Metric",
    "MetricGrid",
    "PlotlyFigure",
    "TableColumn",
    "TextBlock",
    "TrackerRow",
]
