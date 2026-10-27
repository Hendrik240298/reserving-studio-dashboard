"""Fullscreen desktop acceptance, not merely a no-overflow check."""

from __future__ import annotations

import pytest
from panel_dashboard.demo import export_demo
from test_panel_prototype_browser import browser_page, ready


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    return export_demo(tmp_path_factory.mktemp("panel-fullscreen") / "dashboard.html")


@pytest.mark.parametrize("width,height", [(1920, 1080), (2560, 1440), (3840, 2160)])
def test_analytical_workspace_uses_full_desktop_with_useful_chart_proportions(
    artifact, width, height
):
    with browser_page(viewport={"width": width, "height": height}) as (
        page,
        errors,
        remote,
    ):
        ready(page, artifact.as_uri())
        page.wait_for_function("qaPlot().clientWidth > 0")
        bounds = page.evaluate("""() => ({
            main: qaDeep(document, '.pd-pages')[0].getBoundingClientRect().toJSON(),
            chart: qaPlot().getBoundingClientRect().toJSON(),
            viewport: [innerWidth, innerHeight], pageWidth: document.documentElement.scrollWidth
        })""")
        assert bounds["main"]["right"] >= width - 40, (
            "Do not cap the whole workspace and leave most of 4K unused"
        )
        assert bounds["pageWidth"] <= width
        assert bounds["chart"]["height"] >= height * 0.60, (
            "Size chart height as well as width"
        )
        assert bounds["chart"]["width"] / bounds["chart"]["height"] <= 3.0
        assert bounds["chart"]["bottom"] <= height - 20, (
            "Tracker chart must fit the desktop analytical view"
        )
        assert not errors
        assert not remote
