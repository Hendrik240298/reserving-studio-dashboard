"""Shared evidence polish preserves numerical and chronological contracts."""

from copy import deepcopy
from dataclasses import replace
from urllib.parse import unquote
from xml.etree import ElementTree as ET

import pandas as pd
import pytest

from reserving_studio_dashboard import DataTable, TableColumn, TableSurface, triangle
from reserving_studio_dashboard.model import validate_evidence
from reserving_studio_dashboard.rendering import _sparkline, format_value, render_block
from test_dash_rendering import flatten


def sample(rows, *, ages=("3", "6")):
    return DataTable(
        "ratios", "Link ratios",
        (TableColumn("uwy", "UWY"), *(TableColumn(k, k, "number") for k in ages)),
        tuple(dict(uwy=str(2020 + i), **dict(zip(ages, values, strict=True))) for i, values in enumerate(rows)),
    )


def cells(surface):
    return [n for n in flatten(render_block(surface)) if type(n).__name__ == "Td"]


def test_column_colors_are_independent_preserve_raw_evidence_and_chronology():
    table = sample(((-2, 100), (0, 200), (2, 300)))
    before = deepcopy(table)
    surface = triangle(table, color_scale="column")
    rendered = cells(surface)
    colors = [[getattr(c, "style", {}).get("backgroundColor") for c in rendered[i:i+3]] for i in range(0, 9, 3)]
    assert all(row[0] is None for row in colors), "UWYs are not colored"
    assert colors[0][1] == colors[0][2] and colors[2][1] == colors[2][2]
    assert len({row[1] for row in colors}) == 3 and None not in {row[1] for row in colors}
    assert [getattr(c, "data-value") for c in rendered] == ["2020", "-2", "100", "2021", "0", "200", "2022", "2", "300"]
    assert rendered[1].children == "(2)" and "da-negative" in rendered[1].className
    assert table == before and surface.table is table
    assert not any(type(n).__name__ == "AgGrid" for n in flatten(render_block(surface)))
    assert all(not getattr(c, "style", {}) for c in cells(triangle(table)))


@pytest.mark.parametrize("rows", [((0, 2), (0, None)), ((-1e308, 1e308), (0, 1e308), (1e308, None)), ((5e-324, 1), (1e-323, None))])
def test_column_colors_handle_finite_extremes_zero_uniform_singletons_and_missing(rows):
    rendered = cells(triangle(sample(rows), color_scale="column"))
    for cell in rendered:
        color = getattr(cell, "style", {}).get("backgroundColor", "")
        assert "nan" not in color.lower() and "inf" not in color.lower()
        if "da-future" in cell.className:
            assert not color and cell.children == ""
    second = rendered[2]
    assert second.style["backgroundColor"] == "rgb(242, 244, 243)", "uniform and singleton columns are neutral"


@pytest.mark.parametrize("option", ["global", "", True, [], 1])
def test_column_color_api_is_validated_for_helpers_and_direct_surfaces(option):
    table = sample(((1, 2),))
    with pytest.raises(ValueError, match="color_scale"):
        triangle(table, color_scale=option)
    with pytest.raises(ValueError, match="color_scale"):
        validate_evidence(TableSurface(table, color_scale=option))


def test_column_color_option_cannot_silently_apply_to_record_grids():
    with pytest.raises(ValueError, match="triangle"):
        validate_evidence(TableSurface(sample(((1, 2),)), color_scale="column"))


def test_ratio_precision_is_local_and_leaves_amount_percent_and_default_formats_unchanged():
    table = sample(((1.23456, -0.0008), (0, None)))
    rendered = cells(triangle(table, number_decimals=3))
    assert [rendered[i].children for i in (1, 2, 4)] == ["1.235", "(0.001)", "0.000"]
    assert cells(triangle(table))[1].children == "1.23"
    assert format_value(1.23456, "number") == "1.23"
    mixed = replace(table, columns=(TableColumn("uwy", "UWY"), TableColumn("3", "Amount", "amount"), TableColumn("6", "Ratio", "percent")))
    assert [c.children for c in cells(triangle(mixed, number_decimals=3))[:3]] == ["2020", "1", "(0.1%)"]


@pytest.mark.parametrize("precision", [-1, True, 1.5, "3", 16, []])
def test_precision_is_bounded_and_strictly_validated(precision):
    with pytest.raises(ValueError, match="number_decimals"):
        triangle(sample(((1, 2),)), number_decimals=precision)


def test_explicit_unavailable_cells_do_not_relax_future_region_or_invent_values():
    table = sample(((None, 1.23456, None), (0, pd.NA, None)), ages=("3", "6", "9"))
    with pytest.raises(ValueError, match="trailing"):
        triangle(table)
    surface = triangle(table, unavailable_cells=(("2020", "3"), ("2021", "6")), color_scale="column", number_decimals=3)
    rendered = cells(surface)
    for index in (1, 6):
        cell = rendered[index]
        assert cell.children == "—" and cell.title == "Unavailable"
        assert "da-unavailable" in cell.className and "da-future" not in cell.className
        assert getattr(cell, "data-value") == "" and not cell.style
    assert rendered[3].children == "" and rendered[3].title == "Unobserved"
    assert rendered[2].children == "1.235" and rendered[5].children == "0.000"
    assert table.rows[0]["3"] is None and table.rows[1]["6"] is pd.NA
    # An explicit unavailable declaration must not conceal a separate future gap.
    with pytest.raises(ValueError, match="trailing"):
        triangle(sample(((None, None, 1),), ages=("3", "6", "9")), unavailable_cells=(("2020", "3"),))


@pytest.mark.parametrize("coordinates", [None, "2020:3", [("2020", "3")], (("2020", "3"), ("2020", "3")), ((2020, "3"),), (("2020", "uwy"),), (("2099", "3"),), (("2020", "6"),), (("2020", "99"),), (("2020",),)])
def test_unavailable_coordinates_are_explicit_unique_missing_existing_numeric_cells(coordinates):
    with pytest.raises(ValueError, match="unavailable_cells"):
        triangle(sample(((None, 1),)), unavailable_cells=coordinates)


def test_unavailable_contract_is_validated_on_direct_surfaces_and_keeps_chronology():
    table = sample(((None, 1), (0, None)))
    with pytest.raises(ValueError, match="triangle"):
        validate_evidence(TableSurface(table, unavailable_cells=(("2020", "3"),)))
    for changed in (replace(table, rows=tuple(reversed(table.rows))), replace(table, columns=tuple(reversed(table.columns)))):
        with pytest.raises(ValueError):
            triangle(changed, unavailable_cells=(("2020", "3"),))


def spark_root(values):
    return ET.fromstring(unquote(_sparkline(values, "Observed history").src.split(",", 1)[1]))


def test_sparkline_uses_observed_extent_not_unknown_calendar_and_preserves_internal_gaps():
    values = [None, 0, 2, None, 4, 6] + [None] * 34
    before = values.copy()
    root = spark_root(values)
    lines = root.findall("{*}polyline")
    points = [[tuple(map(float, p.split(","))) for p in line.attrib["points"].split()] for line in lines]
    assert len(points) == 2 and [len(p) for p in points] == [2, 2]
    assert points[0][0][0] <= 4 and points[-1][-1][0] >= 112
    assert points[1][0][0] - points[0][-1][0] == pytest.approx(2 * (points[0][1][0] - points[0][0][0]), abs=0.02)
    assert ET.tostring(root) == ET.tostring(spark_root(values[:-34]))
    assert values == before


def test_sparkline_strokes_are_thin_non_scaling_and_single_observation_not_extrapolated():
    root = spark_root((0, 2, None, 4))
    for line in root.findall("{*}polyline"):
        assert float(line.attrib["stroke-width"]) <= 1.25
        assert line.attrib.get("vector-effect") == "non-scaling-stroke"
    single = spark_root((None, 0, None, None))
    point = single.find("{*}circle")
    assert 50 < float(point.attrib["cx"]) < 66
    assert not single.findall("{*}polygon")
    assert len(single.find("{*}polyline").attrib["points"].split()) == 1


def test_records_use_native_flex_with_minimum_width_and_retain_grid_interactions():
    grid = next(n for n in flatten(render_block(sample(((1, 2),)))) if type(n).__name__ == "AgGrid")
    assert "flex" not in grid.defaultColDef, "keep per-column native sizing explicit"
    for column in grid.columnDefs:
        assert column.get("flex", 0) > 0
        assert "width" not in column
        assert column["minWidth"] >= 76
        assert column["sortable"] and column["filter"] and column["resizable"]


def test_navigator_gives_histories_more_horizontal_weight_than_amounts_and_ratios():
    import re

    from reserving_studio_dashboard import Choice, View, ViewResult
    from reserving_studio_dashboard.blocks import TrackerRow
    from reserving_studio_dashboard.rendering import render_result

    view = View("nav", "History", lambda c, s: None, (Choice("uwy", "UWY", ("2026",), "2026"),), second_sparkline_label="Claims")
    row = TrackerRow("2026", 0.5, 10, (0, 1, None), (0, None, 1))
    nav = next(n for n in flatten(render_result(ViewResult(rows=(row,)), view, {"uwy": "2026"})) if getattr(n, "className", "") == "da-navigator")
    columns = nav.style["--da-navigator-columns"]
    weights = [float(v) for v in re.findall(r"([.\d]+)fr", columns)]
    assert len(weights) == 4 and min(weights[2:]) >= 2 * max(weights[:2])
    assert len(nav.children[1].children) == 5


def test_unavailable_observed_cells_cannot_follow_a_future_region():
    table = sample(((None, None),))
    with pytest.raises(ValueError, match="trailing"):
        triangle(table, unavailable_cells=(("2020", "6"),))


def test_native_records_fill_wide_workspace_scroll_narrow_and_keep_sort_resize():
    from pathlib import Path

    from playwright.sync_api import expect

    from reserving_studio_dashboard import Dashboard, Page, create_app
    from test_dash_browser import browser

    evidence = Path.cwd() / "build/verification/polish-rendering"
    evidence.mkdir(parents=True, exist_ok=True)

    table = sample(((3, 1, 2, 3, 4, 5), (1, 2, 3, 4, 5, 6), (2, 3, 4, 5, 6, 7)), ages=("3", "6", "9", "12", "15", "18"))
    app = create_app(Dashboard("Polish", "Synthetic", (Page("records", "Records", (table,)),)))
    with browser(app, (3840, 2160)) as (page, *_):
        expect(page.locator(".ag-row")).to_have_count(3)
        page.wait_for_function("""() => {const v=document.querySelector('.ag-center-cols-viewport'), headers=[...document.querySelectorAll('.ag-header-cell')], last=document.querySelector('.ag-row[row-index="0"] [col-id="18"]'); return v && last && headers.length === 7 && Math.abs(headers.reduce((s,e)=>s+e.getBoundingClientRect().width,0)-v.clientWidth)<3 && Math.abs(last.getBoundingClientRect().right-v.getBoundingClientRect().right)<3}""")
        page.screenshot(path=str(evidence / "records-wide.png"), full_page=True)
        header = page.locator('.ag-header-cell[col-id="3"]')
        header.locator(".ag-header-cell-label").click()
        expect(page.locator('.ag-row[row-index="0"] [col-id="3"]')).to_have_text("1.00")
        header.locator(".ag-header-cell-filter-button").click(force=True)
        page.locator(".ag-filter-body-wrapper input").first.fill("2")
        expect(page.locator(".ag-row")).to_have_count(1)
        expect(page.locator('.ag-row [col-id="3"]')).to_have_text("2.00")
        page.locator(".ag-filter-body-wrapper input").first.fill("")
        expect(page.locator(".ag-row")).to_have_count(3)
        page.keyboard.press("Escape")
        before = header.bounding_box()["width"]
        handle = header.locator(".ag-header-cell-resize").bounding_box()
        page.mouse.move(handle["x"] + handle["width"] / 2, handle["y"] + 10)
        page.mouse.down()
        page.mouse.move(handle["x"] + 55, handle["y"] + 10, steps=5)
        page.mouse.up()
        assert header.bounding_box()["width"] > before + 30
        # A fresh grid retains flex sizing at narrow width; native user resize
        # intentionally disables flex only for the manually resized column.
        page.set_viewport_size({"width": 600, "height": 1080})
        page.reload()
        expect(page.locator(".ag-row")).to_have_count(3)
        page.wait_for_function("() => {const e=document.querySelector('.ag-center-cols-viewport'); return e && e.querySelector('.ag-center-cols-container').clientWidth > e.clientWidth}")
        expect(page.locator('.ag-row[row-index="0"] [col-id="3"]')).to_be_visible()
        page.wait_for_function("() => [...document.querySelectorAll('.ag-header-cell')].some(e=>e.getBoundingClientRect().width >= 110)")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.screenshot(path=str(evidence / "records-narrow.png"), full_page=True)
