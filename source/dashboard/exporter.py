"""Render dashboard blocks as a single, self-contained HTML document."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from plotly.offline import get_plotlyjs

from dashboard.blocks import DashboardPage, DataTable, Grid, PlotlyFigure, StaticDashboard, TrackerPanel, ValueFormat


class StaticHtmlExporter:
    """Export a :class:`DashboardPage` without requiring a web server to view it."""

    def __init__(self) -> None:
        template_dir = Path(__file__).with_name("templates")
        self._environment = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(enabled_extensions=("html", "j2")),
        )
        self._environment.filters["display_value"] = _display_value
        self._environment.filters["sort_value"] = _sort_value
        self._environment.filters["sparkline_points"] = _sparkline_points

    def render(self, page: DashboardPage) -> str:
        """Return the fully inlined HTML document for *page*."""
        _validate_page(page)
        figures = {
            block.id: _figure_payload(block.figure)
            for block in _walk_blocks(page.blocks)
            if isinstance(block, PlotlyFigure)
        }
        template = self._environment.get_template("page.html.j2")
        return template.render(page=page, figures=figures, plotly_js=get_plotlyjs())

    def write(self, page: DashboardPage, output_path: str | Path) -> Path:
        """Render *page* and write it to *output_path*."""
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(self.render(page), encoding="utf-8")
        return destination

    def render_dashboard(self, dashboard: StaticDashboard) -> str:
        """Return a standalone sidebar-and-tab dashboard modelled on production."""
        _validate_dashboard(dashboard)
        figures = {
            block.id: _figure_payload(block.figure)
            for block in _walk_blocks(block for tab in dashboard.tabs for block in tab.blocks)
            if isinstance(block, PlotlyFigure)
        }
        tracker_payloads = {
            block.id: {
                "default_figure_state": block.default_figure_state,
                "figure_state_controls": list(block.figure_state_controls),
                "states": {
                    state.key: {
                        "figure": _figure_payload(state.figure),
                        "trace_indices": dict(state.trace_indices),
                    }
                    for state in block.figure_states
                },
            }
            for block in _walk_blocks(block for tab in dashboard.tabs for block in tab.blocks)
            if isinstance(block, TrackerPanel)
        }
        template = self._environment.get_template("standalone.html.j2")
        return template.render(
            dashboard=dashboard,
            figures=figures,
            tracker_payloads=tracker_payloads,
            plotly_js=get_plotlyjs(),
        )

    def write_dashboard(self, dashboard: StaticDashboard, output_path: str | Path) -> Path:
        """Write the standalone dashboard to a self-contained HTML file."""
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(self.render_dashboard(dashboard), encoding="utf-8")
        return destination


def _figure_payload(figure: Any) -> dict[str, Any]:
    """Normalise Plotly figures through Plotly's JSON encoder before templating."""
    if isinstance(figure, dict):
        return figure
    if not hasattr(figure, "to_json"):
        raise TypeError("PlotlyFigure.figure must be a Plotly figure or JSON-compatible dict")
    return json.loads(figure.to_json())


def _validate_page(page: DashboardPage) -> None:
    """Fail early when browser DOM IDs would collide."""
    identifiers: list[str] = []
    for block in page.blocks:
        if isinstance(block, (DataTable, PlotlyFigure, TrackerPanel)):
            identifiers.append(block.id)

    duplicates = sorted({identifier for identifier in identifiers if identifiers.count(identifier) > 1})
    if duplicates:
        raise ValueError(f"Dashboard block IDs must be unique: {', '.join(duplicates)}")


def _validate_dashboard(dashboard: StaticDashboard) -> None:
    tab_ids = [tab.id for tab in dashboard.tabs]
    duplicates = sorted({identifier for identifier in tab_ids if tab_ids.count(identifier) > 1})
    if duplicates:
        raise ValueError(f"Dashboard tab IDs must be unique: {', '.join(duplicates)}")
    if not dashboard.tabs:
        raise ValueError("A dashboard must contain at least one tab")

    page = DashboardPage(
        title=dashboard.title,
        metadata=[],
        blocks=list(_walk_blocks(block for tab in dashboard.tabs for block in tab.blocks)),
    )
    _validate_page(page)


def _walk_blocks(blocks: Any):
    """Yield blocks recursively so grids do not hide renderable child blocks."""
    for block in blocks:
        yield block
        if isinstance(block, Grid):
            if not block.blocks:
                raise ValueError("A grid must contain at least one block")
            if len(block.blocks) != len(block.column_percentages):
                raise ValueError("Grid blocks and column percentages must have equal length")
            if any(percentage <= 0 for percentage in block.column_percentages):
                raise ValueError("Grid column percentages must be positive")
            if not math.isclose(sum(block.column_percentages), 100.0, abs_tol=0.01):
                raise ValueError("Grid column percentages must sum to 100")
            yield from _walk_blocks(block.blocks)


def _display_value(value: Any, value_format: ValueFormat) -> str:
    if _is_missing(value):
        return "-"
    if value_format == "text":
        return str(value)

    numeric = float(value)
    if value_format == "amount":
        return f"EUR {numeric:,.0f}"
    if value_format == "percent":
        return f"{numeric:.1%}"
    if numeric.is_integer():
        return f"{numeric:,.0f}"
    return f"{numeric:,.2f}"


def _sort_value(value: Any) -> str:
    if _is_missing(value):
        return ""
    return str(value)


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    return isinstance(value, float) and math.isnan(value)


def _sparkline_points(values: Any) -> str:
    """Scale a numeric sequence into a compact inline SVG polyline."""
    numeric = [float(value) for value in values if not _is_missing(value)]
    if len(numeric) < 2:
        return ""

    width, height, padding = 150, 62, 5
    minimum, maximum = min(numeric), max(numeric)
    spread = maximum - minimum or 1.0
    return " ".join(
        f"{padding + index * (width - 2 * padding) / (len(numeric) - 1):.1f},"
        f"{height - padding - (value - minimum) / spread * (height - 2 * padding):.1f}"
        for index, value in enumerate(numeric)
    )
