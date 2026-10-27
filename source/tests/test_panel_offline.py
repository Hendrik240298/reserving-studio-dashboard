from __future__ import annotations

import panel as pn
import pytest


def test_native_panel_export_has_no_external_stylesheets(tmp_path):
    from panel_dashboard.offline import save_offline

    view = pn.Column(pn.widgets.Select(label="View", options=["Relative", "Absolute"]))
    output = save_offline(view, tmp_path / "dashboard.html", title="Offline dashboard")
    html = output.read_text()

    assert "Offline dashboard" in html
    assert "https://cdn.holoviz.org/panel/" not in html
    assert "data:text/css;base64," in html


def test_foreign_active_stylesheet_is_rejected():
    from panel_dashboard.offline import inline_panel_resources

    with pytest.raises(ValueError, match="External resource"):
        inline_panel_resources(
            '<link rel="stylesheet" href="https://example.org/theme.css">'
        )
