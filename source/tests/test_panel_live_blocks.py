"""Live function seam exercised in Python; offline exports freeze one snapshot."""

from importlib import import_module

import panel as pn
from bokeh.document import Document
from dashboard.blocks import DashboardTab, Metric, MetricGrid, StaticDashboard
from panel_dashboard.renderer import render_dashboard


def test_live_provider_is_called_when_native_selection_changes_and_updates_models():
    example = import_module("examples.panel_live_blocks")
    calls = []

    def provider(version):
        calls.append(version)
        return StaticDashboard(
            "Function-driven example",
            "Synthetic",
            [
                DashboardTab(
                    "results",
                    "Results",
                    "Results",
                    "",
                    [
                        MetricGrid(
                            [
                                Metric(
                                    "Incurred",
                                    1200 if version == "Base" else 1500,
                                    "amount",
                                )
                            ]
                        )
                    ],
                )
            ],
        )

    selector = pn.widgets.Select(options=["Base", "Revised"], value="Base")
    view = example.live_dashboard(provider, selector)
    root = view.get_root(Document())
    assert calls[-1] == "Base"
    assert any(
        "1,200" in str(getattr(model, "text", "")) for model in root.references()
    )
    selector.value = "Revised"
    assert calls[-1] == "Revised"
    assert any(
        "1,500" in str(getattr(model, "text", "")) for model in root.references()
    )
    assert not any(
        "1,200" in str(getattr(model, "text", "")) for model in root.references()
    )


def test_selected_definition_export_does_not_embed_live_provider(tmp_path):
    example = import_module("examples.panel_live_blocks")
    provider = example.synthetic_definition
    view = render_dashboard(provider("Revised"))
    from panel_dashboard.offline import save_offline

    output = save_offline(view, tmp_path / "chosen.html")
    html = output.read_text()
    assert "Revised" in html and "Snapshot version" not in html
    assert "deterministic synthetic inputs" in html.lower()
