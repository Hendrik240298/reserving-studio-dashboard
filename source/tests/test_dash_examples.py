"""Synthetic reference calculation contract."""

import pytest

from reserving_studio_dashboard.examples import sensitivity


@pytest.mark.parametrize(
    "value", [None, True, "1.0", float("nan"), float("inf"), 0.79, 1.41]
)
def test_reference_rejects_invalid_sensitivity_assumptions(value):
    with pytest.raises(ValueError, match="ultimate_multiplier"):
        sensitivity._ultimate_multiplier({"ultimate_multiplier": value})

def test_reference_calculation_requires_exact_declared_assumptions():
    for assumptions in ({}, {"ultimate_multiplier": 1.0, "tail": 1.2}):
        with pytest.raises(ValueError, match="ultimate_multiplier"):
            sensitivity.calculate_sensitivity(assumptions)
    for value in (0.8, 1, 1.4):
        assert (
            sensitivity.calculate_sensitivity({"ultimate_multiplier": value})[
                "ultimate_multiplier"
            ]
            == value
        )

def test_reference_calculation_is_declared_ultimate_sensitivity_with_json_context():
    import json
    from copy import deepcopy

    from reserving_studio_dashboard.examples.calendar_data import prepare_calendar_data

    data = prepare_calendar_data()
    original = deepcopy(data.rows)
    assert hasattr(sensitivity, "calculate_sensitivity"), "Synthetic calculate seam missing"
    context = sensitivity.calculate_sensitivity({"ultimate_multiplier": 1.1})
    assert json.loads(json.dumps(context, allow_nan=False)) == context
    assert context["ultimate_multiplier"] == 1.1
    assert "synthetic" in context["provenance"].lower()
    for source, row in zip(data.rows, context["rows"], strict=True):
        assert row["ultimate"] == pytest.approx(source["ultimate"] * 1.1)
        assert row["ibnr"] == pytest.approx(row["ultimate"] - source["incurred"])
        assert row["loss_ratio"] == pytest.approx(
            row["ultimate"] / source["ultimate_gwp"]
        )
        assert row["incurred_completion"] == pytest.approx(
            source["incurred"] / row["ultimate"]
        )
        for field in ("incurred", "gwp", "gep", "ultimate_gwp", "ultimate_gep", "uwy"):
            assert row[field] == source[field]
    assert data.rows == original
    context["rows"][0]["ultimate"] = -1
    assert (
        sensitivity.calculate_sensitivity({"ultimate_multiplier": 1.0})["rows"][0]
        == data.rows[0]
    )
