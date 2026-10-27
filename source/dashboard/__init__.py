"""Reusable, static-first dashboard building blocks."""

from dashboard.blocks import (
    Control,
    ControlBar,
    DashboardTab,
    DashboardPage,
    DataTable,
    Grid,
    KeyValueList,
    Metric,
    MetricGrid,
    PlotlyFigure,
    StaticDashboard,
    TableColumn,
    TextBlock,
    TrackerPanel,
    TrackerFigureState,
    TrackerRow,
)
from dashboard.exporter import StaticHtmlExporter

__all__ = [
    "Control",
    "ControlBar",
    "DashboardTab",
    "DashboardPage",
    "DataTable",
    "Grid",
    "KeyValueList",
    "Metric",
    "MetricGrid",
    "PlotlyFigure",
    "StaticHtmlExporter",
    "StaticDashboard",
    "TableColumn",
    "TextBlock",
    "TrackerPanel",
    "TrackerFigureState",
    "TrackerRow",
]
