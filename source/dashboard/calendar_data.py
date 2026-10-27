"""Prepared, calendar-consistent synthetic data; no models or renderer imports."""

from __future__ import annotations

import calendar
import csv
import hashlib
import io
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import cast

PUBLIC_QUARTERLY_SOURCE_URL = (
    "https://raw.githubusercontent.com/casact/chainladder-python/"
    "master/chainladder/utils/data/quarterly.csv"
)


# Independent selected anchors, not extrapolations of each latest observation.
# (ultimate gross premium, selected loss ultimate, loss-development timescale)
_COHORT_ANCHORS = (
    (3_950_000, 2_620_000, 40),
    (4_180_000, 2_780_000, 34),
    (4_420_000, 3_180_000, 46),
    (3_820_000, 3_060_000, 39),
    (4_660_000, 3_330_000, 52),
    (4_950_000, 3_010_000, 44),
    (5_420_000, 3_650_000, 48),
    (5_880_000, 4_220_000, 36),
    (6_240_000, 4_540_000, 54),
    (6_650_000, 4_720_000, 42),
)


@dataclass(frozen=True)
class MeasureHistory:
    """UWY-major matrices; None is unobserved, zero is a real amount."""

    cumulative: tuple[tuple[int | float | None, ...], ...]
    incremental: tuple[tuple[int | float | None, ...], ...]


def cumulative_to_incremental(
    values: tuple[int | float | None, ...],
) -> tuple[int | float | None, ...]:
    """Difference an observed prefix from zero; corrections may be negative.

    Only trailing None is allowed: an interior gap would make a following
    difference a multi-quarter movement rather than a quarterly increment.
    """
    previous: int | float = 0
    result = []
    missing = False
    for index, value in enumerate(values):
        if value is None:
            missing = True
            result.append(None)
            continue
        if missing:
            raise ValueError(f"Cumulative history has an interior gap at index {index}")
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid cumulative amount at index {index}: {value!r}")
        result.append(value - previous)
        previous = value
    return tuple(result)


@dataclass(frozen=True)
class PreparedCalendarData:
    """Rows and histories share UWY order; dates include masked future quarters."""

    segment: str
    valuation: str
    data_cutoff: str
    metadata: dict[str, str]
    uwys: tuple[str, ...]
    development_months: tuple[int, ...]
    observation_dates: tuple[tuple[str, ...], ...]
    observed_mask: tuple[tuple[bool, ...], ...]
    rows: tuple[dict[str, int | float | str], ...]
    histories: dict[str, MeasureHistory]

    @property
    def incurred(self) -> int:
        return sum(cast(int, row["incurred"]) for row in self.rows)

    @property
    def premium(self) -> int:
        """Latest observed GWP; not the ultimate loss-ratio denominator."""
        return sum(cast(int, row["gwp"]) for row in self.rows)

    @property
    def ultimate(self) -> int:
        return sum(cast(int, row["ultimate"]) for row in self.rows)

    @property
    def ibnr(self) -> int:
        return self.ultimate - self.incurred

    @property
    def loss_ratio(self) -> float:
        return self.ultimate / sum(cast(int, row["ultimate_gwp"]) for row in self.rows)


def prepare_calendar_data() -> PreparedCalendarData:
    """Ten annual Jan-1 UWYs observed quarterly through 2026-09-30."""
    uwys = tuple(str(year) for year in range(2017, 2027))
    months = tuple(range(3, 121, 3))
    dates = tuple(
        tuple(
            date(
                int(uwy) + (age - 1) // 12,
                (age - 1) % 12 + 1,
                calendar.monthrange(int(uwy) + (age - 1) // 12, (age - 1) % 12 + 1)[1],
            ).isoformat()
            for age in months
        )
        for uwy in uwys
    )
    cutoff = "2026-09-30"
    mask = tuple(tuple(value <= cutoff for value in row) for row in dates)
    matrices = {measure: [] for measure in ("gwp", "gep", "incurred")}
    rows = []
    for index, (premium, loss, speed) in enumerate(_COHORT_ANCHORS):
        # Writing throughout the UWY, then small endorsements. Earning is a
        # causal lag of written premium, never a rescaling of the latest point.
        written_weights = (20 + index, 26 - index % 4, 29 + index % 3, 18, 5, 2, 1)
        earning_lags = (12, 22, 28, 24, 14)
        cumulative = {measure: [] for measure in matrices}
        for quarter, age in enumerate(months):
            if not mask[index][quarter]:
                for values in cumulative.values():
                    values.append(None)
                continue
            written_share = sum(written_weights[: quarter + 1]) / sum(written_weights)
            earned_weight = sum(
                weight * lag
                for writing_quarter, weight in enumerate(written_weights)
                for lag_quarter, lag in enumerate(earning_lags)
                if writing_quarter + lag_quarter <= quarter
            )
            earned_share = earned_weight / (sum(written_weights) * sum(earning_lags))
            loss_share = 0.92 * (1 - math.exp(-((age / speed) ** 1.2))) + 0.08 * (
                1 - math.exp(-max(0, age - (12 + 3 * (index % 4))) / 15)
            )
            cumulative["gwp"].append(round(premium * written_share))
            cumulative["gep"].append(round(premium * earned_share))
            cumulative["incurred"].append(round(loss * loss_share))
        latest = sum(mask[index]) - 1
        row = {measure: values[latest] for measure, values in cumulative.items()}
        row.update(
            uwy=uwys[index],
            premium=row["gwp"],
            ultimate=loss,
            ultimate_gwp=premium,
            ultimate_gep=premium,
            ibnr=loss - row["incurred"],
            loss_ratio=loss / premium,
            gwp_completion=row["gwp"] / premium,
            gep_completion=row["gep"] / premium,
            incurred_completion=row["incurred"] / loss,
            latest_development_months=months[latest],
            latest_observation_date=dates[index][latest],
        )
        rows.append(row)
        for measure, values in cumulative.items():
            matrices[measure].append(tuple(values))
    histories = {
        measure: MeasureHistory(
            tuple(values), tuple(cumulative_to_incremental(row) for row in values)
        )
        for measure, values in matrices.items()
    }
    return PreparedCalendarData(
        segment="Synthetic Motor Portfolio",
        valuation="2026 Q3",
        data_cutoff=cutoff,
        metadata={
            "currency": "EUR",
            "amount_unit": "EUR (unscaled)",
            "rate_unit": "fraction",
            "provenance": "Deterministic synthetic fixture; not production or model calibration",
            "loss_ratio_basis": "Selected loss ultimate / ultimate GWP",
            "premium_basis": "GWP and GEP: gross annual-cohort premium, same final contract scope",
            "origin_basis": "Annual underwriting year, January 1 start",
            "development_basis": "Quarter-end observations; development age in months",
        },
        uwys=uwys,
        development_months=months,
        observation_dates=dates,
        observed_mask=mask,
        rows=tuple(rows),
        histories=histories,
    )


@dataclass(frozen=True)
class PublicQuarterlyData:
    """Validation-only public sample; original rows retain their raw strings."""

    rows: tuple[dict[str, str], ...]
    sha256: str
    metadata: dict[str, str]
    uwys: tuple[str, ...]
    development_months: tuple[int, ...]
    observation_dates: tuple[tuple[str, ...], ...]
    observed_mask: tuple[tuple[bool, ...], ...]
    data_cutoff: str
    histories: dict[str, MeasureHistory]


def load_public_quarterly_csv(
    path: str | Path,
    *,
    expected_sha256: str | None = None,
) -> PublicQuarterlyData:
    """Load a local original-format CSV; never fetch or shift its dates.

    The source labels observations by quarter-start month, not quarter end.
    The first Jan-labelled quarter is age 3, Apr is 6, and so on. Those labels
    are retained verbatim; they are not re-dated into the synthetic fixture.
    """
    if expected_sha256 is not None and (
        type(expected_sha256) is not str
        or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
    ):
        raise ValueError(
            "Expected SHA-256 must be an exact 64-character lowercase hexadecimal token"
        )
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("SHA-256 mismatch for local quarterly CSV")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if reader.fieldnames != ["development", "origin", "incurred", "paid"]:
        raise ValueError(
            "CSV columns must be development,origin,incurred,paid in source order"
        )
    rows = tuple(reader)
    if not rows:
        raise ValueError("Quarterly CSV is empty")
    keys = set()
    for line, row in enumerate(rows, start=2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"CSV fields are malformed at line {line}")
        origin, label = row["origin"], row["development"]
        if not re.fullmatch(r"[0-9]{4}", origin) or int(origin) == 0:
            raise ValueError(f"Invalid annual origin at line {line}: {origin!r}")
        if not re.fullmatch(r"[0-9]{4}-(01|04|07|10)", label) or label[:4] == "0000":
            raise ValueError(
                f"Invalid original quarter label at line {line}: {label!r}"
            )
        if label < origin + "-01":
            raise ValueError(f"Development is before origin at line {line}")
        key = (origin, label)
        if key in keys:
            raise ValueError(f"Duplicate origin/development at line {line}: {key}")
        keys.add(key)
        for measure in ("incurred", "paid"):
            try:
                amount = float(row[measure])
            except ValueError as exc:
                raise ValueError(f"Invalid {measure} amount at line {line}") from exc
            if not math.isfinite(amount) or amount < 0:
                raise ValueError(f"Invalid {measure} amount at line {line}")
    uwys = tuple(sorted({row["origin"] for row in rows}))
    cutoff = max(row["development"] for row in rows)
    max_age = (int(cutoff[:4]) - int(uwys[0])) * 12 + int(cutoff[5:]) + 2
    months = tuple(range(3, max_age + 1, 3))
    dates = tuple(
        tuple(
            f"{int(uwy) + (age - 3) // 12:04d}-{(age - 3) % 12 + 1:02d}"
            for age in months
        )
        for uwy in uwys
    )
    lookup = {(row["origin"], row["development"]): row for row in rows}
    mask = tuple(
        tuple((uwy, label) in lookup for label in labels)
        for uwy, labels in zip(uwys, dates, strict=True)
    )
    for uwy, labels, flags in zip(uwys, dates, mask, strict=True):
        if flags != tuple(label <= cutoff for label in labels):
            raise ValueError(
                f"Incomplete quarterly calendar history for origin {uwy} through {cutoff}"
            )
    histories = {}
    for measure in ("incurred", "paid"):
        matrix = tuple(
            tuple(
                float(lookup[(uwy, label)][measure]) if observed else None
                for label, observed in zip(labels, flags, strict=True)
            )
            for uwy, labels, flags in zip(uwys, dates, mask, strict=True)
        )
        histories[measure] = MeasureHistory(
            matrix, tuple(cumulative_to_incremental(values) for values in matrix)
        )
    return PublicQuarterlyData(
        rows=rows,
        sha256=digest,
        uwys=uwys,
        development_months=months,
        observation_dates=dates,
        observed_mask=mask,
        data_cutoff=cutoff,
        histories=histories,
        metadata={
            "source_url": PUBLIC_QUARTERLY_SOURCE_URL,
            "currency": "Unspecified by source",
            "amount_unit": "Original sample amount (unscaled; currency unspecified)",
            "development_basis": "Original quarter-start labels; age is inclusive quarter index x 3 months",
            "limitations": "Incurred/paid sample only; premiums, selected ultimates and claim records are unavailable",
        },
    )
