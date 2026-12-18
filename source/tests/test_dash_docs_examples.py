"""Run the copyable examples straight from the Markdown against the installed package."""

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from playwright.sync_api import expect

import reserving_studio_dashboard as rsd
from test_dash_browser import browser, navigate
from test_dash_value_filter_browser import open_filter

ROOT = Path(__file__).parents[2]


def documented_namespace(filename, index=0):
    path = ROOT / "docs" / filename
    snippets = re.findall(r"^```python\n(.*?)^```$", path.read_text(encoding="utf-8"), re.M | re.S)
    namespace: dict[str, Any] = {"__name__": "documentation_example"}
    exec(compile(snippets[index], str(path), "exec"), namespace)
    return namespace


def documented_app(filename, index=0):
    return documented_namespace(filename, index)["app"]


def test_documented_records_preserve_zero_and_missing_and_filter_on_status():
    app = documented_app("build-a-review-page.md")
    with browser(app) as (page, *_):
        cells = page.locator('.ag-center-cols-container [col-id="loss_ratio"]')
        expect(cells).to_have_text(["62.5%", "0.0%", "—"])
        _, popup = open_filter(page, "status")
        popup.get_by_role("searchbox", name="Search values").fill("review")
        expect(page.locator('.ag-center-cols-container [col-id="uwy"]')).to_have_text(["2023"])
        popup.get_by_role("button", name="Reset").click()
        expect(cells).to_have_count(3)


def test_documented_tracker_highlights_the_selected_year():
    app = documented_app("build-a-review-page.md", 1)
    with browser(app) as (page, *_):
        selected = page.locator('.da-uwy-row[aria-pressed="true"]')
        expect(selected).to_contain_text("2024")
        page.locator(".da-uwy-row").filter(has_text="2023").click()
        expect(selected).to_contain_text("2023")


def test_documented_calculation_requires_an_explicit_action():
    app = documented_app("connect-a-calculation.md")
    with browser(app) as (page, *_):
        expect(page.get_by_text("100,000", exact=True)).to_be_visible()
        multiplier = page.get_by_role("spinbutton", name="Multiplier")
        multiplier.fill("1.2")
        multiplier.press("Tab")
        expect(page.get_by_text("Unapplied changes", exact=False)).to_be_visible()
        expect(page.get_by_text("100,000", exact=True)).to_be_visible()
        page.get_by_role("button", name="Calculate", exact=True).click()
        expect(page.get_by_text("120,000", exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_text("100,000", exact=True)).to_be_visible()


def test_documented_link_ratio_editor_updates_and_keeps_last_good_fit():
    app = documented_app("edit-link-ratios.md")
    with browser(app) as (page, *_):
        factors = page.locator('[data-factor-row="LDF"] td')
        expect(factors).to_have_text("1.30000")
        page.get_by_role("button", name=re.compile("Exclude UWY 2023")).click()
        expect(factors).to_have_text("1.20000")
        results = navigate(page, "Results")
        expect(results.locator('.ag-center-cols-container [col-id="factor"]')).to_have_text("1.20")
        fit = navigate(page, "Fit")
        button = page.get_by_role("button", name=re.compile("Exclude UWY 2022"))
        button.click()
        error = fit.get_by_text("Fit failed", exact=False)
        expect(error).to_be_visible()
        expect(factors).to_have_text("1.20000")
        button.click()
        expect(error).to_have_count(0)
        expect(factors).to_have_text("1.20000")


def test_documented_method_values_keep_units_separate_when_switching_basis():
    example = documented_namespace("edit-link-ratios.md")
    method_values = documented_namespace("edit-link-ratios.md", 1)["method_values"]
    year = "2023"
    calls = []

    def table(key, label, value_format):
        return rsd.DataTable("reserves", "Reserves", [
            rsd.TableColumn("uwy", "UWY"),
            rsd.TableColumn("method", "Method"),
            rsd.TableColumn(key, label, value_format),
        ], [{"uwy": year, "method": "CL", key: method_values[year]["CL"][key]}])

    def fit(draft):
        calls.append(draft)
        return initial

    base = example["editor"]
    initial = replace(
        base.initial,
        results=table("reserve_eur", "Reserve (EUR)", "amount"),
        relative_results=table("reserve_share", "Reserve / premium", "percent"),
        method_values=method_values,
    )
    editor = replace(base, initial=initial, controls=rsd.LinkRatioControls((), ("12",), {year: 0.65}), fit=fit)
    app = rsd.create_app(rsd.Dashboard("Link-ratio review", "Synthetic motor", [
        rsd.Page("fit", "Fit", [editor]),
        rsd.Page("results", "Results", [editor.results_block()]),
        rsd.Page("apriori", "A priori", [editor.apriori_block()]),
    ]))
    with browser(app) as (page, *_):
        results = navigate(page, "Results")
        amount = results.locator('.ag-center-cols-container [col-id="reserve_eur"]')
        share = results.locator('.ag-center-cols-container [col-id="reserve_share"]')
        expect(amount).to_have_text("12,500")
        results.get_by_text("Relative", exact=True).click()
        expect(share).to_have_text("12.5%")
        results.locator('.ag-center-cols-container [col-id="method"]').dblclick()
        results.locator('.ag-cell-edit-wrapper .ag-select').press("Enter")
        page.get_by_role("option", name="BF", exact=True).click()
        expect(share).to_have_text("15.0%")
        results.get_by_text("Absolute", exact=True).click()
        expect(amount).to_have_text("15,000")
        assert not calls
