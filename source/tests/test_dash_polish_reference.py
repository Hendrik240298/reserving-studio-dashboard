"""Current reference presentation without changing numerical evidence."""

import re

import pytest

from reserving_studio_dashboard.examples.reference import (
    build_calculation,
    build_dashboard,
)
from reserving_studio_dashboard.examples.reference_data import (
    prepare_incurred_tracker,
    prepare_premium_tracker,
)


@pytest.mark.parametrize("alpha", ["±8%", "±12%", "±16%"])
def test_absolute_incurred_tracker_contains_only_cohort_amounts(alpha):
    context = build_calculation().initial_context
    data = prepare_incurred_tracker(
        {"uwy": "2026", "alpha": alpha, "view": "EUR Absolute"}, context
    )
    assert not data.reference
    assert not data.lower
    assert not data.upper
    view = next(p for p in build_dashboard().pages if p.id == "tracker").blocks[0]
    result = view.provider(
        {"uwy": "2026", "alpha": alpha, "view": "EUR Absolute"}, context
    )
    assert len(result.blocks[0].figure.data) == 10
    assert all(t.name.isdigit() and not t.fill for t in result.blocks[0].figure.data)
    relative = prepare_incurred_tracker(
        {"uwy": "2026", "alpha": alpha, "view": "% Relative"}, context
    )
    for raw, ratio in zip(data.series, relative.series, strict=True):
        assert raw.primary_value == ratio.primary_value
        assert raw.development == ratio.development
        assert raw.ratio == ratio.ratio


@pytest.mark.parametrize("measure", ["GWP", "GEP"])
def test_absolute_premium_tracker_has_no_scaled_relative_reference(measure):
    data = prepare_premium_tracker(
        {"uwy": "2026", "measure": measure, "view": "EUR Absolute"},
        build_calculation().initial_context,
    )
    assert not data.reference and not data.lower and not data.upper
    assert data.y_format == ",.0f"
    assert all(s.primary_value is not None for s in data.series)


def test_reference_uses_final_result_labels_and_puts_calculation_in_gallery():
    from reserving_studio_dashboard import KeyValueList, TextBlock, View
    from reserving_studio_dashboard.examples.reference import (
        actual_vs_expected_view,
        create_demo_app,
    )
    from test_dash_reference import _components

    dashboard = build_dashboard()
    calculation = build_calculation()
    assert calculation.position == "before"
    labels = [dashboard.segment, dashboard.description, calculation.title, calculation.description]
    for page in dashboard.pages:
        labels.extend([page.label, page.description])
        for block in page.blocks:
            labels.append(getattr(block, "title", ""))
            if isinstance(block, TextBlock):
                labels.extend(block.paragraphs)
            elif isinstance(block, KeyValueList):
                labels.extend(value for pair in block.values for value in pair)
            elif isinstance(block, View):
                labels.extend(c.label for c in block.controls)
                choices = {c.key: c.default for c in block.controls}
                result = block.provider(choices, calculation.initial_context)
                for evidence in result.blocks:
                    if hasattr(evidence, "figure"):
                        labels.extend(t.name or "" for t in evidence.figure.data)
    labels.append(actual_vs_expected_view({}, calculation.initial_context).blocks[0].metrics[0].detail)
    assert not re.search(r"synthetic|demo|baseline|prepared", " ".join(labels), re.I)
    layout = create_demo_app().server.test_client().get("/_dash-layout").get_json()
    status = next(n for n in _components(layout) if n["props"].get("id") == "da-calculation-status")
    assert status["props"]["children"] == ""
    results = next(n for n in _components(layout) if n["props"].get("id") == {"component": "Navigation", "part": "page", "key": "results"})
    assert not any(n["props"].get("id") == "da-calculate" for n in _components(results))
    components = next(n for n in _components(layout) if n["props"].get("id") == {"component": "Navigation", "part": "page", "key": "components"})
    children = components["props"]["children"]
    assert children[1]["props"]["className"] == "da-card da-calculation"


@pytest.mark.parametrize("measure", ["Incurred", "GWP", "GEP"])
def test_link_ratio_preparation_returns_chronological_raw_factors(measure):
    from reserving_studio_dashboard.examples import reference_data
    from reserving_studio_dashboard.examples.calendar_data import prepare_calendar_data

    prepare = getattr(reference_data, "prepare_link_ratio_data", None)
    assert callable(prepare), "Link ratios need ordinary independent preparation"
    base = prepare_calendar_data()
    table = prepare({"measure": measure}, build_calculation().initial_context, base=base)
    assert [c.key for c in table.columns] == ["uwy", *map(str, base.development_months[1:])]
    for row, values in zip(table.rows, base.histories[measure.lower()].cumulative, strict=True):
        for age, left, right in zip(base.development_months[1:], values, values[1:], strict=False):
            expected = right / left if left and right is not None else None
            assert row[str(age)] == expected
    assert not table.description


def test_link_ratio_zero_denominator_stays_missing_not_zero():
    from dataclasses import replace

    from reserving_studio_dashboard.examples import reference_data
    from reserving_studio_dashboard.examples.calendar_data import prepare_calendar_data
    from reserving_studio_dashboard.examples.reference import triangle_analysis_view
    from reserving_studio_dashboard.rendering import render_block
    from test_dash_rendering import flatten

    prepare = getattr(reference_data, "prepare_link_ratio_data", None)
    assert callable(prepare)
    base = prepare_calendar_data()
    history = base.histories["incurred"]
    first = (0, *history.cumulative[0][1:])
    base = replace(base, histories={**base.histories, "incurred": replace(history, cumulative=(first, *history.cumulative[1:]))})
    table = prepare({"measure": "Incurred"}, build_calculation().initial_context, base=base)
    assert table.rows[0]["6"] is None
    assert table.rows[0]["9"] == first[2] / first[1]
    (surface,) = triangle_analysis_view(
        {"measure": "Incurred"}, build_calculation().initial_context, base=base
    ).blocks
    assert surface.unavailable_cells == (("2017", "6"),)
    cells = [n for n in flatten(render_block(surface)) if type(n).__name__ == "Td"]
    assert cells[1].children == "—" and cells[1].title == "Unavailable"
    assert cells[2].children != "—" and "da-future" not in cells[2].className


def test_analysis_view_uses_standard_numerical_triangle_and_measure_selection():
    from reserving_studio_dashboard import TableSurface

    analysis = next(p for p in build_dashboard().pages if p.id == "triangle-analysis").blocks[0]
    assert [c.key for c in analysis.controls] == ["measure"]
    for measure in ("Incurred", "GWP", "GEP"):
        (surface,) = analysis.provider({"measure": measure}, build_calculation().initial_context).blocks
        assert isinstance(surface, TableSurface)
        assert surface.triangular
        assert surface.table.title == f"{measure} link ratios"
        assert surface.color_scale is None


def test_raw_triangle_is_not_value_colored():
    from reserving_studio_dashboard.examples.reference import triangle_view

    (surface,) = triangle_view(
        {"measure": "Incurred", "view": "Incremental"},
        build_calculation().initial_context,
    ).blocks
    assert surface.color_scale is None
