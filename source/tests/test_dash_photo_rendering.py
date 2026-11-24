"""Compact analytical evidence without changing raw numerical contracts."""

import pytest
from dash_dashboard import DataTable, TableColumn, TableSurface
from dash_dashboard.rendering import render_block
from test_dash_rendering import flatten


def record_grid(count):
    table = DataTable(
        "records",
        "Results",
        (TableColumn("uwy", "UWY"), TableColumn("amount", "Amount", "amount")),
        tuple({"uwy": str(2000 + i), "amount": i} for i in range(count)),
    )
    return next(c for c in flatten(render_block(table)) if type(c).__name__ == "AgGrid")


def test_record_table_is_dense_content_sized_and_keeps_large_table_virtualization():
    small, large = record_grid(10), record_grid(1000)
    options = small.dashGridOptions
    assert 32 <= options["rowHeight"] <= 34
    assert options["headerHeight"] in (36, 38)
    assert 76 <= small.columnDefs[0]["minWidth"] <= 90
    assert 100 <= small.columnDefs[1]["minWidth"] <= 120
    assert "flex" not in small.defaultColDef
    assert (
        options["headerHeight"] + 10 * options["rowHeight"]
        <= int(small.style["height"][:-2])
        < 450
    )
    assert large.style["height"] == "560px"
    assert not large.dashGridOptions.get("suppressRowVirtualisation", False)
    assert large.dashGridOptions.get("domLayout", "normal") == "normal"
    theme = options["theme"]["function"]
    assert "themeQuartz.withParams" in theme
    assert all(color in theme for color in ("#f4f5f4", "#dfe3df", "#29322f"))


def test_triangle_accounting_negatives_and_latest_observed_zero_keep_raw_values():
    table = DataTable(
        "triangle",
        "Payments",
        (
            TableColumn("uwy", "UWY"),
            TableColumn("3", "3", "amount"),
            TableColumn("6", "6", "amount"),
            TableColumn("9", "9", "amount"),
        ),
        (
            {"uwy": "2024", "3": -1250, "6": 0, "9": None},
            {"uwy": "2025", "3": -2500, "6": None, "9": None},
            {"uwy": "2026", "3": None, "6": None, "9": None},
        ),
    )
    cells = [
        c
        for c in flatten(render_block(TableSurface(table, True, 1000, "EUR k")))
        if type(c).__name__ == "Td"
    ]
    assert cells[1].children == "(1.25)"
    assert "da-negative" in cells[1].className and "da-latest" not in cells[1].className
    assert cells[1].title == "-1250" and getattr(cells[1], "data-value") == "-1250"
    assert cells[2].children == "0.00" and "da-latest" in cells[2].className
    assert cells[5].children == "(2.50)"
    assert all(name in cells[5].className for name in ("da-latest", "da-negative"))
    assert sum("da-latest" in c.className for c in cells) == 2
    assert cells[3].children == "" and cells[3].className == "da-future"
    from dash_dashboard.rendering import format_value

    assert format_value(-1250, "amount") == "-1,250", "public formatter stays stable"


def test_records_use_real_accounting_formatters_without_scaling_ratios(monkeypatch):
    from pathlib import Path

    import test_dash_browser
    from dash_dashboard import Dashboard, Page, create_app
    from playwright.sync_api import expect

    monkeypatch.setattr(
        test_dash_browser,
        "EVIDENCE",
        Path(__file__).parents[2] / "build/verification/photo-rendering",
    )
    table = DataTable(
        "negative",
        "Results",
        (
            TableColumn("uwy", "UWY"),
            TableColumn("amount", "Amount", "amount"),
            TableColumn("ratio", "Ratio", "percent"),
            TableColumn("number", "Number", "number"),
        ),
        (
            {"uwy": "2026", "amount": -1250, "ratio": -0.125, "number": -2.5},
            {"uwy": "2027", "amount": 0, "ratio": 0, "number": None},
        ),
    )
    surface = TableSurface(table, amount_scale=1000, amount_unit="EUR k")
    grid = next(
        c for c in flatten(render_block(surface)) if type(c).__name__ == "AgGrid"
    )
    assert "(,.2f" in grid.columnDefs[1]["valueFormatter"]["function"]
    assert (
        grid.columnDefs[1]["cellClassRules"]["da-negative"]
        == "params.value != null && params.value < 0"
    )
    assert grid.rowData[0]["amount"] == -1250
    app = create_app(
        Dashboard("Test", "Synthetic", (Page("results", "Results", (surface,)),))
    )
    with test_dash_browser.browser(app) as (page, *_):
        first = page.locator('.ag-row[row-index="0"]')
        expect(first.locator('[col-id="amount"]')).to_have_text("(1.25)")
        expect(first.locator('[col-id="ratio"]')).to_have_text("(12.5%)")
        expect(first.locator('[col-id="number"]')).to_have_text("(2.50)")
        assert first.locator('[col-id="amount"]').evaluate(
            "e=>e.classList.contains('da-negative')"
        )
        second = page.locator('.ag-row[row-index="1"]')
        expect(second.locator('[col-id="amount"]')).to_have_text("0.00")
        expect(second.locator('[col-id="number"]')).to_have_text("—")


def navigator(amounts, ratios=None, show_ratio=True):
    from dash_dashboard import Choice, View, ViewResult
    from dash_dashboard.rendering import render_result
    from dashboard.blocks import TrackerRow

    rows = tuple(
        TrackerRow(
            str(2020 + i),
            primary_value=value,
            ratio=(ratios[i] if ratios else None),
            development=(0, None, 2),
        )
        for i, value in enumerate(amounts)
    )
    years = tuple(row.uwy for row in rows)
    view = View(
        "nav",
        "Development",
        lambda c, s: ViewResult(),
        (Choice("uwy", "UWY", years, years[0]),),
        show_ratio=show_ratio,
    )
    result = ViewResult(rows=rows)
    return list(flatten(render_result(result, view, {"uwy": years[0]})))


def test_navigator_bubbles_show_compact_magnitudes_and_keep_raw_accessible_amounts():
    import math

    from dash_dashboard.aio import ViewAIO

    amounts = (0, 80_000, 14_200_000, None, -3_550_000)
    nodes = navigator(amounts)
    badges = [c for c in nodes if "da-amount-badge" in getattr(c, "className", "")]
    assert [b.children for b in badges] == ["0", "80k", "14.2m", "—", "(3.5m)"]
    sizes = [float(b.style["--da-bubble-size"].removesuffix("px")) for b in badges]
    assert all(44 <= size <= 58 for size in sizes)
    assert sizes[0] == sizes[3] == 44 and sizes[2] == 58
    assert sizes[0] < sizes[1] < sizes[4] < sizes[2]
    assert math.isclose(sizes[4] ** 2 - 44**2, (58**2 - 44**2) / 4, abs_tol=0.1)
    assert all("da-uwy-amount" in b.className for b in badges)
    assert badges[2].title == "14,200,000"
    buttons = [c for c in nodes if type(c).__name__ == "Button"]
    assert buttons[2].id == ViewAIO.ids.row("nav", "2022")
    assert "14,200,000" in getattr(buttons[2], "aria-label")
    assert getattr(buttons[0], "aria-pressed") == "true"


def test_ratio_markers_bound_position_not_actual_percentage_and_respect_declaration():
    import pandas as pd

    ratios = (0, 0.6, 1.35, -0.2, None, pd.NA, float("nan"))
    nodes = navigator((0,) * len(ratios), ratios)
    tracks = [c for c in nodes if getattr(c, "className", "") == "da-ratio-track"]
    dots = [c for c in nodes if getattr(c, "className", "") == "da-ratio-dot"]
    assert len(tracks) == 4 and len(dots) == 4
    assert [d.style["left"] for d in dots] == ["0%", "60%", "100%", "0%"]
    assert all(getattr(track, "aria-hidden") == "true" for track in tracks)
    texts = [
        c.children for c in nodes if getattr(c, "className", "") == "da-ratio-value"
    ]
    assert texts == ["0.0%", "60.0%", "135.0%", "-20.0%", "—", "—", "—"]
    buttons = [c for c in nodes if type(c).__name__ == "Button"]
    assert "135.0%" in getattr(buttons[2], "aria-label")
    hidden = navigator((0,), (float("inf"),), show_ratio=False)
    assert not any("da-ratio" in getattr(c, "className", "") for c in hidden)
    for bad in (float("inf"), -float("inf"), 1e308, -1e308):
        with pytest.raises(ValueError):
            navigator((0,), (bad,))


@pytest.mark.parametrize(
    "amounts", [(0, 0), (None, None), (1e308, -1e308, 5e-324), (5e-324, 0)]
)
def test_magnitude_bubbles_remain_finite_for_extreme_or_missing_amounts(amounts):
    import math

    nodes = navigator(amounts)
    badges = [c for c in nodes if "da-amount-badge" in getattr(c, "className", "")]
    assert len(badges) == len(amounts)
    assert all(math.isfinite(float(b.style["--da-bubble-size"][:-2])) for b in badges)
    assert all(44 <= float(b.style["--da-bubble-size"][:-2]) <= 58 for b in badges)
    assert all(len(b.children) <= 11 for b in badges)


def test_sparklines_shade_only_supplied_observed_runs_never_unknown_future():
    from urllib.parse import unquote
    from xml.etree import ElementTree as ET

    from dash_dashboard.rendering import _sparkline

    label = '<unsafe> & "observations"'
    image = _sparkline((0, 2, None, 3, 4, None, None), label)
    root = ET.fromstring(unquote(image.src.split(",", 1)[1]))
    ns = {"s": "http://www.w3.org/2000/svg"}
    lines, areas = root.findall("s:polyline", ns), root.findall("s:polygon", ns)
    assert len(areas) == len(lines) == 2
    for line, area in zip(lines, areas, strict=True):
        points = line.attrib["points"].split()
        polygon = area.attrib["points"].split()
        assert polygon[1:-1] == points
        assert polygon[0] == points[0].split(",")[0] + ",27.00"
        assert polygon[-1] == points[-1].split(",")[0] + ",27.00"
        assert area.attrib["fill"] != "none" and float(area.attrib["fill-opacity"]) > 0
        assert max(float(p.split(",")[0]) for p in polygon) <= 113
    assert not root.findall("s:path", ns), "no projected or extrapolated path"
    assert root.find("s:title", ns).text == label and image.alt == label
    singleton = ET.fromstring(
        unquote(_sparkline((0, None, None), label).src.split(",", 1)[1])
    )
    assert singleton.findall("s:circle", ns), "a single observed zero remains visible"


def test_selected_summary_precedes_tracker_and_uses_exact_supplied_evidence_only():
    nodes = navigator((14_200_000, 80_000), (1.35, 0.4))
    summaries = [
        c for c in nodes if getattr(c, "className", "") == "da-tracker-summary"
    ]
    assert len(summaries) == 1
    texts = [
        c.children
        for c in flatten(summaries[0])
        if isinstance(getattr(c, "children", None), str)
    ]
    assert texts == ["UWY 2020", "Amount · EUR: 14,200,000", "Selected LR: 135.0%"]
    root = nodes[0]
    assert root.children[0] is summaries[0]
    assert "da-tracker-layout" in root.children[1].className
    hidden = navigator((0,), (None,), show_ratio=False)
    summary = next(
        c for c in hidden if getattr(c, "className", "") == "da-tracker-summary"
    )
    assert [
        c.children
        for c in flatten(summary)
        if isinstance(getattr(c, "children", None), str)
    ] == ["UWY 2020", "Amount · EUR: 0"]
