"""Shared analytical colors support the ten-cohort workbench."""

import plotly.graph_objects as go
from panel_dashboard.renderer import _styled_figure


def _white_contrast(color):
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    luminance = sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    return 1.05 / (luminance + 0.05)


def test_shared_palette_distinguishes_ten_cohorts_with_readable_strokes():
    palette = _styled_figure(go.Figure()).layout.colorway
    assert len(set(palette)) >= 10
    assert all(_white_contrast(color) >= 3 for color in palette)
