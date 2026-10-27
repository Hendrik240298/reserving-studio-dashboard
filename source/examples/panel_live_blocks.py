"""Small block-authoring / Python-provider example, with no server deployment.

Call live_dashboard(provider, selector) in a Python-backed Panel application.
For offline delivery, call provider(selected_value) and export that definition's
rendered view instead. An HTML snapshot cannot execute the provider function.
"""

from __future__ import annotations

import panel as pn
from dashboard.blocks import (
    DashboardTab,
    DataTable,
    Metric,
    MetricGrid,
    StaticDashboard,
    TableColumn,
)
from panel_dashboard.renderer import render_dashboard


def live_dashboard(definition_provider, selector):
    """Native pn.bind is the live seam; the provider returns a validated definition.

    Switching snapshots rebuilds the dashboard and resets its local UI state.
    This deliberately minimal example does not claim background jobs, caching,
    production adapters or deployment. Individual analytical controls continue
    to update persistent native panes inside each dashboard instance.
    """
    return pn.Column(
        selector,
        pn.bind(lambda choice: render_dashboard(definition_provider(choice)), selector),
        sizing_mode="stretch_width",
    )


def synthetic_definition(version="Base"):
    """Concise composition; replace data preparation, not widget/CSS mechanics."""
    rows = [
        {"uwy": "2024", "incurred": 800},
        {"uwy": "2025", "incurred": 400 if version == "Base" else 700},
    ]
    return StaticDashboard(
        "Function-driven block example",
        "Synthetic",
        [
            DashboardTab(
                "results",
                "Results",
                f"{version} snapshot",
                "Deterministic synthetic inputs.",
                [
                    MetricGrid(
                        [
                            Metric(
                                "Incurred",
                                sum(row["incurred"] for row in rows),
                                "amount",
                                "EUR",
                            )
                        ]
                    ),
                    DataTable(
                        "incurred-evidence",
                        "Prepared incurred · EUR",
                        [
                            TableColumn("uwy", "UWY"),
                            TableColumn("incurred", "Incurred", "amount"),
                        ],
                        rows,
                    ),
                ],
            )
        ],
        footer="Synthetic function-seam example.",
    )


def example():
    selector = pn.widgets.Select(
        label="Snapshot version", options=["Base", "Revised"], value="Base"
    )
    return live_dashboard(synthetic_definition, selector)
