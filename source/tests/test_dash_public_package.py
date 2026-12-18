"""Guard the distribution boundary and the documented quickstart."""

import importlib
import runpy
import tomllib
from pathlib import Path

from playwright.sync_api import expect

from test_dash_browser import browser

ROOT = Path(__file__).parents[2]
PACKAGE = "reserving_studio_dashboard"


def test_distribution_has_one_branded_namespace():
    with (ROOT / "pyproject.toml").open("rb") as file:
        config = tomllib.load(file)
    assert config["project"]["name"] == "reserving-studio-dashboard"
    assert config["tool"]["setuptools"]["packages"]["find"]["include"] == [
        PACKAGE,
        f"{PACKAGE}.*",
    ]
    toolkit = importlib.import_module(PACKAGE)
    assert toolkit.Dashboard.__module__.startswith(f"{PACKAGE}.")
    assert toolkit.DataTable.__module__.startswith(f"{PACKAGE}.")
    for former in ("dash_dashboard", "dashboard", "dash_examples", "panel_dashboard"):
        assert not (ROOT / "source" / former / "__init__.py").exists()


def test_quickstart_switches_between_cumulative_incurred_and_paid():
    script = ROOT / "examples/minimal_dashboard.py"
    expected = script.read_text(encoding="utf-8").split("\n\n", 1)[1].strip()
    for path in ("README.md", "docs/quickstart.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        snippet = text.split("```python\n", 1)[1].split("```", 1)[0]
        assert snippet.strip() == expected, path
    app = runpy.run_path(str(script))["app"]
    with browser(app, (1280, 900)) as (page, *_):
        expect(page.get_by_role("heading", name="Cumulative incurred claims")).to_be_visible()
        rows = page.locator(".da-page:not([hidden]) tbody tr")
        expect(rows).to_have_count(2)
        expect(rows.first.get_by_role("cell").last).to_have_text("125.00")
        expect(rows.last.get_by_role("cell").last).to_be_empty()
        page.get_by_role("option", name="Paid", exact=True).click()
        expect(page.get_by_role("heading", name="Cumulative paid claims")).to_be_visible()
        expect(rows.first.get_by_role("cell").last).to_have_text("105.00")
        expect(rows.last.get_by_role("cell").nth(1)).to_have_text("0.00")
        expect(rows.last.get_by_role("cell").last).to_be_empty()
