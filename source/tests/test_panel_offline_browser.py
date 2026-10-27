from __future__ import annotations

import os
from pathlib import Path

import panel as pn
import plotly.graph_objects as go
from playwright.sync_api import sync_playwright


def test_embedded_plotly_callback_works_offline_without_remote_requests(tmp_path):
    from panel_dashboard.offline import save_offline

    os.environ.setdefault(
        "PLAYWRIGHT_BROWSERS_PATH",
        str(Path(__file__).parents[2] / ".venv-panel" / "browsers"),
    )
    pn.extension("plotly", inline=True)
    selector = pn.widgets.Select(
        label="View", options=["Relative", "Absolute"], value="Relative"
    )

    def figure(view):
        return go.Figure(
            go.Scatter(x=[1, 2, 3], y=[1, 2, 3] if view == "Relative" else [10, 20, 30])
        )

    output = save_offline(
        pn.Column(selector, pn.bind(figure, selector)), tmp_path / "offline.html"
    )
    remote_requests = []
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(offline=True)
        page = context.new_page()
        page.on(
            "request",
            lambda request: (
                remote_requests.append(request.url)
                if request.url.startswith(("http://", "https://"))
                else None
            ),
        )
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(output.as_uri())
        page.wait_for_function(
            "document.querySelector('body') && window.Bokeh !== undefined"
        )
        selector_locator = page.locator("select")
        selector_locator.wait_for()
        selector_locator.select_option("Absolute")
        page.wait_for_function("""() => {
            function find(root) {
                const plot = root.querySelector('.js-plotly-plot');
                if (plot?.data?.[0]?.y?.[0] === 10) return true;
                return [...root.querySelectorAll('*')].some(element => element.shadowRoot && find(element.shadowRoot));
            }
            return find(document);
        }""")
        assert not errors
        assert not remote_requests
        context.close()
        browser.close()
