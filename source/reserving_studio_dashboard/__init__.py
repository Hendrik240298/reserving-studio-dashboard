"""Opinionated analytical blocks over Dash; no numerical model dependency."""

from .analytical import TrackerData, TrackerSeries, development_tracker, triangle
from .blocks import (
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
from .model import (
    Calculation,
    Choice,
    Dashboard,
    LinkRatioControls,
    LinkRatioDraft,
    LinkRatioFit,
    LinkRatioTriangle,
    NumberInput,
    Page,
    TableSurface,
    View,
    ViewResult,
)


def create_app(dashboard, *, calculation=None, page_panels=None):
    """Build a Dash application without starting a server."""
    from .app import create_app as build

    return build(dashboard, calculation=calculation, page_panels=page_panels)


__all__ = [
    "TrackerData",
    "TrackerSeries",
    "development_tracker",
    "triangle",
    "Calculation",
    "Choice",
    "Dashboard",
    "LinkRatioControls",
    "LinkRatioDraft",
    "LinkRatioFit",
    "LinkRatioTriangle",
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
