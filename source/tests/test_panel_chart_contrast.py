"""Real SVG colors, alpha compositing and contrast against chart white."""

import re

from test_panel_parity_browser import artifact as artifact  # noqa: PLC0414 -- pytest fixture re-export
from test_panel_parity_browser import browser_page, navigate, open_page


def contrast_white(rgb, opacity=1):
    values = [(channel * opacity + 255 * (1 - opacity)) / 255 for channel in rgb]
    linear = [
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values
    ]
    return 1.05 / (sum(v * w for v, w in zip(linear, (0.2126, 0.7152, 0.0722))) + 0.05)


def test_rendered_essential_preview_and_tracker_strokes_meet_graphical_contrast(
    artifact,
):
    with browser_page() as (page, errors, remote):
        open_page(page, artifact)
        navigate(page, "Triangle Analysis")
        strokes = page.evaluate("""() => {const p=deep(document,'.js-plotly-plot').find(p=>p.data.length===6 && p.data[5].name.includes('Illustrative'));
            return [...p.querySelectorAll('.scatterlayer .trace .js-line')].map(path=>getComputedStyle(path).stroke);} """)
        assert len(strokes) == 6
        for stroke in strokes:
            rgb = [float(v) for v in re.findall(r"[\d.]+", stroke)[:3]]
            assert contrast_white(rgb) >= 3, stroke
        navigate(page, "Incurred Tracker")
        values = page.evaluate(
            """() => scopePlot('.pd-scope-incurred-tracker').data.slice(0,5).map(t=>({color:t.line.color,opacity:t.opacity})) """
        )
        for value in values:
            rgb = [int(value["color"][i : i + 2], 16) for i in (1, 3, 5)]
            assert contrast_white(rgb, value["opacity"]) >= 3, value
        assert not errors
        assert not remote
