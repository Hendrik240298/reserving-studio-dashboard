"""Calendar fixture regressions; public-sample tests are local and network-free."""

import csv
import hashlib
import importlib
import io
import json
import os
from datetime import date
from pathlib import Path

import pytest

SMALL_SAMPLE = """development,origin,incurred,paid
2000-01,2000,0,0
2000-04,2000,12,3
2000-07,2000,10,8
2000-10,2000,15,11
2001-01,2000,20,18
2001-01,2001,4,1
"""


def test_public_csv_keeps_original_dates_measures_and_corrective_movements(tmp_path):
    path = tmp_path / "quarterly.csv"
    path.write_text(SMALL_SAMPLE)
    load = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).load_public_quarterly_csv
    data = load(path, expected_sha256=hashlib.sha256(SMALL_SAMPLE.encode()).hexdigest())
    assert data.uwys == ("2000", "2001")
    assert data.development_months == (3, 6, 9, 12, 15)
    assert data.data_cutoff == "2001-01"
    assert data.observation_dates[0] == (
        "2000-01",
        "2000-04",
        "2000-07",
        "2000-10",
        "2001-01",
    )
    assert data.observation_dates[1] == (
        "2001-01",
        "2001-04",
        "2001-07",
        "2001-10",
        "2002-01",
    )
    assert data.observed_mask == ((True,) * 5, (True, False, False, False, False))
    assert data.rows == tuple(csv.DictReader(io.StringIO(SMALL_SAMPLE)))
    assert set(data.histories) == {"incurred", "paid"}
    assert data.histories["incurred"].cumulative == (
        (0, 12, 10, 15, 20),
        (4, None, None, None, None),
    )
    assert data.histories["incurred"].incremental == (
        (0, 12, -2, 5, 5),
        (4, None, None, None, None),
    )
    assert data.histories["paid"].cumulative[0] == (0, 3, 8, 11, 18)
    assert data.metadata["currency"] == "Unspecified by source"
    assert (
        data.metadata["amount_unit"]
        == "Original sample amount (unscaled; currency unspecified)"
    )
    assert (
        data.metadata["development_basis"]
        == "Original quarter-start labels; age is inclusive quarter index x 3 months"
    )
    assert "premiums" in data.metadata["limitations"]
    assert "claim records" in data.metadata["limitations"]


def test_cached_original_public_sample_schema_calendar_and_reconciliation():
    explicit = os.environ.get("CALENDAR_PUBLIC_SAMPLE")
    if not explicit:
        pytest.skip(
            "Set CALENDAR_PUBLIC_SAMPLE to the cached original quarterly.csv; no network test"
        )
    path = Path(explicit)
    record = json.loads(path.with_name("source.json").read_text())
    data = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).load_public_quarterly_csv(path, expected_sha256=record["sha256"])
    raw_rows = tuple(csv.DictReader(io.StringIO(path.read_text())))
    assert data.rows == raw_rows
    assert len(data.rows) == 276
    assert data.uwys == tuple(str(year) for year in range(1995, 2007))
    assert data.data_cutoff == "2006-01"
    assert data.development_months == tuple(range(3, 136, 3))
    assert tuple(sum(row) for row in data.observed_mask) == tuple(range(45, 0, -4))
    assert record["source_url"] == data.metadata["source_url"]
    assert (
        data.sha256
        == "094b022d6226fc8f01d43c80c5e941a70e25a6e61d55ae3f39eb214e89e3e2c4"
    )
    lookup = {(row["origin"], row["development"]): row for row in raw_rows}
    for index, (uwy, mask, dates) in enumerate(
        zip(data.uwys, data.observed_mask, data.observation_dates, strict=True)
    ):
        for measure, history in data.histories.items():
            running = 0
            for observed, observed_on, total, increment in zip(
                mask, dates, history.cumulative[index], history.incremental[index], strict=True
            ):
                assert observed == (observed_on <= data.data_cutoff)
                if not observed:
                    assert total is None and increment is None
                    continue
                assert total == float(lookup[(uwy, observed_on)][measure])
                running += increment
                assert running == total


@pytest.mark.parametrize(
    "content, message",
    [
        ("development,origin,incurred,paid\n", "empty"),
        (SMALL_SAMPLE.replace("incurred,paid", "incurred,premium"), "columns"),
        (SMALL_SAMPLE + "2001-01,2001,4,1\n", "Duplicate"),
        (SMALL_SAMPLE.replace("2000-04,2000,12,3\n", ""), "calendar"),
        (SMALL_SAMPLE.replace("2001-01,2000,20,18\n", ""), "calendar"),
        (SMALL_SAMPLE.replace("2000-04", "2000-02"), "quarter"),
        (SMALL_SAMPLE.replace("2000-04", "2000-4"), "quarter"),
        (SMALL_SAMPLE.replace("2000-01,2000", "2000-01,2000.0"), "origin"),
        (SMALL_SAMPLE.replace("2000-01,2000", "2000-01,0000"), "origin"),
        (SMALL_SAMPLE.replace("2000-01,2000", "1999-10,2000"), "before origin"),
        (SMALL_SAMPLE.replace("2000-04,2000,12,3", "2000-04,2000,nan,3"), "amount"),
        (SMALL_SAMPLE.replace("2000-04,2000,12,3", "2000-04,2000,12,inf"), "amount"),
        (SMALL_SAMPLE.replace("2000-04,2000,12,3", "2000-04,2000,-12,3"), "amount"),
        (SMALL_SAMPLE.replace("2000-04,2000,12,3", "2000-04,2000,12,"), "amount"),
        (
            SMALL_SAMPLE.replace("2000-04,2000,12,3", "2000-04,2000,12,3,extra"),
            "fields",
        ),
    ],
)
def test_public_csv_rejects_malformed_schema_calendar_and_amounts(
    tmp_path, content, message
):
    path = tmp_path / "bad.csv"
    path.write_text(content)
    load = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).load_public_quarterly_csv
    with pytest.raises(ValueError, match=message):
        load(path)


@pytest.mark.parametrize("expected", ["0" * 64, "wrong", "A" * 64, True])
def test_public_csv_verifies_exact_hash_and_rejects_invalid_hash_tokens(
    tmp_path, expected
):
    path = tmp_path / "quarterly.csv"
    path.write_text(SMALL_SAMPLE)
    load = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).load_public_quarterly_csv
    with pytest.raises(ValueError, match="SHA-256"):
        load(path, expected_sha256=expected)


@pytest.mark.parametrize(
    "values, expected",
    [
        ((0, 12, 12, 9, None, None), (0, 12, 0, -3, None, None)),
        ((1.25, 2.5, None), (1.25, 1.25, None)),
        ((None, None), (None, None)),
        ((), ()),
    ],
)
def test_increment_conversion_preserves_corrections_and_observed_zero(values, expected):
    convert = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).cumulative_to_incremental
    assert convert(values) == expected


@pytest.mark.parametrize(
    "values", [(1, None, 2), (1, float("nan")), (float("inf"),), ("1",), (True,), (-1,)]
)
def test_increment_conversion_rejects_gaps_or_invalid_cumulative_amounts(values):
    convert = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).cumulative_to_incremental
    with pytest.raises(ValueError):
        convert(values)


def test_histories_reconcile_snapshots_to_independent_ultimate_anchors():
    module = importlib.import_module("reserving_studio_dashboard.examples.calendar_data")
    data = module.prepare_calendar_data()
    assert set(data.histories) == {"gwp", "gep", "incurred"}
    assert len(data.rows) == 10
    assert data.rows[0]["ultimate"] == 2_620_000
    assert data.rows[-1]["ultimate"] == 4_720_000
    assert data.rows[-1]["ultimate_gwp"] == 6_650_000
    assert data.rows[-1]["ultimate_gep"] == 6_650_000
    for index, (row, mask) in enumerate(zip(data.rows, data.observed_mask, strict=True)):
        count = sum(mask)
        assert row["uwy"] == data.uwys[index]
        assert row["latest_development_months"] == data.development_months[count - 1]
        assert row["latest_observation_date"] == data.data_cutoff
        for measure, history in data.histories.items():
            cumulative = history.cumulative[index]
            incremental = history.incremental[index]
            assert len(cumulative) == len(incremental) == 40
            running = 0
            for observed, total, delta in zip(mask, cumulative, incremental, strict=True):
                if not observed:
                    assert total is None and delta is None
                else:
                    assert isinstance(total, int) and isinstance(delta, int)
                    assert total >= 0 and delta >= 0
                    running += delta
                    assert running == total
            assert cumulative[count - 1] == row[measure]
        assert row["premium"] == row["gwp"]
        assert 0 < row["incurred"] < row["ultimate"]
        assert row["ibnr"] == row["ultimate"] - row["incurred"]
        assert row["loss_ratio"] == pytest.approx(row["ultimate"] / row["ultimate_gwp"])
        for measure in ("gwp", "gep", "incurred"):
            base = (
                row["ultimate"] if measure == "incurred" else row[f"ultimate_{measure}"]
            )
            assert row[f"{measure}_completion"] == pytest.approx(row[measure] / base)
        assert row["gep"] <= row["gwp"] <= row["ultimate_gwp"]
    assert data.incurred == sum(row["incurred"] for row in data.rows)
    assert data.premium == sum(row["gwp"] for row in data.rows)
    assert data.ultimate == sum(row["ultimate"] for row in data.rows)
    assert data.ibnr == data.ultimate - data.incurred
    assert data.loss_ratio == pytest.approx(
        data.ultimate / sum(row["ultimate_gwp"] for row in data.rows)
    )
    assert data == module.prepare_calendar_data()


def test_premium_histories_develop_plateau_and_preserve_zero_vs_missing():
    data = importlib.import_module(
        "reserving_studio_dashboard.examples.calendar_data"
    ).prepare_calendar_data()
    assert data.metadata["loss_ratio_basis"] == "Selected loss ultimate / ultimate GWP"
    assert (
        data.metadata["premium_basis"]
        == "GWP and GEP: gross annual-cohort premium, same final contract scope"
    )
    gwp = data.histories["gwp"]
    gep = data.histories["gep"]
    assert gwp.incremental[0][15] == gep.incremental[0][15] == 0
    assert gwp.cumulative[0][15] == data.rows[0]["ultimate_gwp"]
    assert gep.cumulative[0][15] == data.rows[0]["ultimate_gep"]
    assert gwp.incremental[-1][3] is None
    assert gwp.cumulative[-1][3] is None
    assert 0 < data.rows[-1]["gwp_completion"] < 1
    assert 0 < data.rows[-1]["gep_completion"] < data.rows[-1]["gwp_completion"]
    normalized = []
    for index, row in enumerate(data.rows):
        gwp_values = gwp.cumulative[index][:3]
        gep_values = gep.cumulative[index][:3]
        assert all(0 < e < w for e, w in zip(gep_values, gwp_values, strict=True))
        assert len(set(gwp_values)) == len(set(gep_values)) == 3
        incurred = data.histories["incurred"].cumulative[index]
        normalized.append(
            tuple(round(value / row["ultimate"], 4) for value in incurred[:3])
        )
    assert len(set(normalized)) == 10


def test_calendar_fixture_has_ten_annual_cohorts_and_common_cutoff_mask():
    module = importlib.import_module("reserving_studio_dashboard.examples.calendar_data")
    data = module.prepare_calendar_data()
    assert data.uwys == tuple(str(year) for year in range(2017, 2027))
    assert data.development_months == tuple(range(3, 121, 3))
    assert data.segment == "Synthetic Motor Portfolio"
    assert data.valuation == "2026 Q3"
    assert data.data_cutoff == "2026-09-30"
    assert data.metadata["currency"] == "EUR"
    assert data.metadata["amount_unit"] == "EUR (unscaled)"
    assert data.metadata["rate_unit"] == "fraction"
    assert (
        data.metadata["provenance"]
        == "Deterministic synthetic fixture; not production or model calibration"
    )
    expected_counts = (39, 35, 31, 27, 23, 19, 15, 11, 7, 3)
    assert tuple(sum(mask) for mask in data.observed_mask) == expected_counts
    for uwy, dates, mask, count in zip(
        data.uwys, data.observation_dates, data.observed_mask, expected_counts, strict=True
    ):
        assert len(dates) == len(mask) == 40
        assert dates[0] == f"{uwy}-03-31"
        assert dates[count - 1] == data.data_cutoff
        assert mask == (True,) * count + (False,) * (40 - count)
        for months, observed_on, observed in zip(data.development_months, dates, mask, strict=True):
            actual = date.fromisoformat(observed_on)
            assert (actual.year - int(uwy)) * 12 + actual.month == months
            assert actual.month in (3, 6, 9, 12)
            assert observed == (observed_on <= data.data_cutoff)
