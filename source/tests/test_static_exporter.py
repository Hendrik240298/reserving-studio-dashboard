from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dashboard import Control, DashboardPage, DashboardTab, DataTable, KeyValueList, Metric, MetricGrid, PlotlyFigure, StaticDashboard, StaticHtmlExporter, TableColumn, TextBlock, TrackerFigureState, TrackerPanel, TrackerRow


class StaticHtmlExporterTests(unittest.TestCase):
    def test_export_is_self_contained_and_escapes_content(self) -> None:
        page = DashboardPage(
            title="Test Page",
            metadata=[("Period", "Jun 2026")],
            blocks=[
                MetricGrid([Metric("Total", 1_250, "amount")]),
                PlotlyFigure("figure", "Figure", {"data": [], "layout": {}}),
                DataTable("table", "Table", [TableColumn("name", "Name")], [{"name": "<script>alert(1)</script>"}]),
                TextBlock("Notes", ["<script>alert(1)</script>"]),
            ],
        )

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "dashboard.html"
            StaticHtmlExporter().write(page, output)
            html = output.read_text(encoding="utf-8")

        self.assertIn("Plotly.newPlot", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script src=", html)
        self.assertNotIn("@import", html)

    def test_duplicate_block_ids_are_rejected(self) -> None:
        page = DashboardPage(
            title="Test Page",
            metadata=[],
            blocks=[
                PlotlyFigure("duplicate", "Figure", {"data": [], "layout": {}}),
                DataTable("duplicate", "Table", [], []),
            ],
        )

        with self.assertRaisesRegex(ValueError, "must be unique"):
            StaticHtmlExporter().render(page)

    def test_dashboard_shell_renders_sidebar_and_tabs(self) -> None:
        dashboard = StaticDashboard(
            title="Dashboard",
            segment="Test segment",
            tabs=[
                DashboardTab("details", "Details", "Details", "Configuration", [KeyValueList("Configuration", [("Period", "Jun 2026")])]),
                DashboardTab("results", "Results", "Results", "Reserving output", []),
            ],
        )

        html = StaticHtmlExporter().render_dashboard(dashboard)

        self.assertIn('id="sidebar-container"', html)
        self.assertIn('id="tab-details"', html)
        self.assertIn('id="tab-results"', html)
        self.assertIn("reserving-studio", html)

    def test_tracker_panel_embeds_linked_state_payload(self) -> None:
        tracker = TrackerPanel(
            id="tracker",
            title="Incurred Tracker",
            rows=[TrackerRow("2025", 0.60, 1_000_000, [0.4, 0.7], selected=True)],
            controls=[
                Control("Underwriting Year", ["2025"], "2025", "uwy"),
                Control("Prediction Interval", ["66.7%"], "66.7%", "alpha"),
            ],
            figure_state_controls=("alpha",),
            figure_states=[
                TrackerFigureState(
                    "alpha=66.7%",
                    {"data": [{"x": [12, 24], "y": [0.4, 0.7]}], "layout": {}},
                    {"2025": 0},
                )
            ],
            default_figure_state="alpha=66.7%",
        )
        dashboard = StaticDashboard(
            title="Dashboard",
            segment="Test segment",
            tabs=[DashboardTab("tracker", "Tracker", "Tracker", "Linked controls", [tracker])],
        )

        html = StaticHtmlExporter().render_dashboard(dashboard)

        self.assertIn('data-tracker-control="uwy"', html)
        self.assertIn("TRACKER_PANELS", html)
        self.assertIn("Plotly.react", html)
        self.assertIn("Plotly.restyle", html)


if __name__ == "__main__":
    unittest.main()
