"""Small application descriptions; numerical work stays in consumer functions."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Any

from .blocks import DataTable, PlotlyFigure, TableColumn, TrackerRow


@dataclass(frozen=True)
class Choice:
    key: str
    label: str
    options: Sequence[str]
    default: str
    presentation: str = dataclass_field(default="select", kw_only=True)


@dataclass(frozen=True)
class NumberInput:
    key: str
    label: str
    default: float
    minimum: float
    maximum: float
    step: float = 0.01


@dataclass(frozen=True)
class TableSurface:
    table: DataTable
    triangular: bool = False
    amount_scale: float = 1.0
    amount_unit: str = ""
    color_scale: str | None = dataclass_field(default=None, kw_only=True)
    number_decimals: int | None = dataclass_field(default=None, kw_only=True)
    unavailable_cells: tuple[tuple[str, str], ...] = dataclass_field(default=(), kw_only=True)
    cell_details: Mapping[tuple[str, str], DataTable] | None = dataclass_field(default=None, kw_only=True)


Cell = tuple[str, str]


@dataclass(frozen=True)
class LinkRatioFit:
    """One fitted snapshot; factor rows align with the triangle's age columns."""

    factors: Mapping[str, Sequence[float | None]]
    tail_multiplier: float | None
    emergence: PlotlyFigure
    results: DataTable
    projected_columns: Sequence[TableColumn] = ()
    relative_results: DataTable | None = None
    method_values: Mapping[str, Mapping[str, Mapping[str, float | None]]] = dataclass_field(default_factory=dict)


@dataclass(frozen=True)
class LinkRatioDraft:
    """Validated inputs for one development fit; method selection is display-only."""

    drops: tuple[Cell, ...]
    choices: Mapping[str, str]
    tail_fit_ages: tuple[str, ...]
    attachment_age: str | None
    apriori: Mapping[str, float]


@dataclass(frozen=True)
class LinkRatioControls:
    """Optional workflow controls around the same triangle and fit lifecycle."""

    choices: Sequence[Choice]
    tail_ages: Sequence[str]
    apriori: Mapping[str, float]
    initial_tail_fit_ages: Sequence[str] = dataclass_field(default=(), kw_only=True)
    initial_attachment_age: str | None = dataclass_field(default=None, kw_only=True)


@dataclass(frozen=True)
class LinkRatioTriangle:
    """Edit observed link ratios; the consumer fits the entire exclusion set."""

    surface: TableSurface
    editable_cells: Sequence[Cell]
    initial: LinkRatioFit
    fit: Callable[[tuple[Cell, ...]], LinkRatioFit] | Callable[[LinkRatioDraft], LinkRatioFit]
    initial_drops: Sequence[Cell] = dataclass_field(default=(), kw_only=True)
    controls: LinkRatioControls | None = dataclass_field(default=None, kw_only=True)
    separate_emergence: bool = dataclass_field(default=False, kw_only=True)

    @property
    def id(self) -> str:
        return self.surface.table.id

    @property
    def state_id(self) -> str:
        """Public store ID for a product-owned session or finalization callback."""
        return f"da-link-ratio-{self.id}--state"

    def results_block(self) -> _LinkRatioResults:
        """Place the fitted records grid on this or another page."""
        return _LinkRatioResults(self)

    def apriori_block(self) -> _LinkRatioApriori:
        """Place the linked a priori editor on its page."""
        return _LinkRatioApriori(self)

    def emergence_block(self) -> _LinkRatioEmergence:
        """Place the linked emergence plot when separate_emergence is enabled."""
        return _LinkRatioEmergence(self)


@dataclass(frozen=True)
class _LinkRatioResults:
    source: LinkRatioTriangle


@dataclass(frozen=True)
class _LinkRatioApriori:
    source: LinkRatioTriangle


@dataclass(frozen=True)
class _LinkRatioEmergence:
    source: LinkRatioTriangle


@dataclass(frozen=True)
class ViewResult:
    """One coherent update: figures, metrics, table and optional UWY evidence."""

    blocks: Sequence[Any] = ()
    rows: Sequence[TrackerRow] = ()
    trace_indices: Mapping[str, int] | None = None


@dataclass(frozen=True)
class View:
    id: str
    title: str
    provider: Callable[[dict[str, str], dict], ViewResult]
    controls: Sequence[Choice] = ()
    primary_label: str = "Amount · EUR"
    show_ratio: bool = True
    first_sparkline_label: str = "Development"
    second_sparkline_label: str | None = None


@dataclass(frozen=True)
class Page:
    id: str
    label: str
    blocks: Sequence[Any]
    title: str = ""
    description: str = ""


@dataclass(frozen=True)
class Dashboard:
    title: str
    segment: str
    pages: Sequence[Page]
    valuation: str = ""
    brand: str = "reserving-studio"
    description: str = ""


@dataclass(frozen=True)
class Calculation:
    """Explicit synchronous action; input edits do not execute the calculation."""

    id: str
    title: str
    inputs: Sequence[NumberInput]
    calculate: Callable[[dict[str, float]], dict]
    initial_context: dict
    button_label: str = "Calculate"
    page_id: str = ""
    description: str = ""
    position: str = dataclass_field(default="before", kw_only=True)


def validate_choices(block: View, values: Mapping[str, str]) -> dict[str, str]:
    expected = {control.key for control in block.controls}
    if not isinstance(values, Mapping) or set(values) != expected:
        raise ValueError(f"{block.id}: expected control keys {sorted(expected)}")
    for control in block.controls:
        if (
            type(values[control.key]) is not str
            or values[control.key] not in control.options
        ):
            raise ValueError(f"{block.id}/{control.key}: unsupported choice")
    return dict(values)


def validate_context(context: dict) -> dict:
    """Bounded JSON only. These are explicitly approved browser-visible results."""
    import json

    def check(value):
        if isinstance(value, dict):
            if any(type(key) is not str for key in value):
                raise ValueError("Context keys must be strings")
            for item in value.values():
                check(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                check(item)

    if type(context) is not dict:
        raise ValueError("Calculation must return a context dictionary")
    check(context)
    try:
        text = json.dumps(context, allow_nan=False)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError("Context must contain finite JSON values") from exc
    if len(text.encode()) > 1_000_000:
        raise ValueError("Context exceeds 1MB; return prepared summaries, not models")
    return json.loads(text)


def validate_assumptions(calculation: Calculation, values: Mapping) -> dict[str, float]:
    import math

    if not isinstance(values, Mapping) or set(values) != {
        field.key for field in calculation.inputs
    }:
        raise ValueError("Unexpected assumption keys")
    result = {}
    for field in calculation.inputs:
        value = values[field.key]
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not field.minimum <= value <= field.maximum
        ):
            raise ValueError(
                f"{field.label}: enter a finite number from {field.minimum} to {field.maximum}"
            )
        result[field.key] = float(value)
    return result


def _identifier(value, path):
    import re

    if type(value) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", value):
        raise ValueError(
            f"{path}: identifier must start with a letter and contain only letters, digits, _ or -"
        )


def validate_evidence(block, path="block", seen=None):
    """Reject unsupported blocks; never silently drop accepted analytical content."""
    import math

    import plotly.graph_objects as go

    from .blocks import Grid, KeyValueList, MetricGrid, TextBlock

    seen = set() if seen is None else seen
    if isinstance(block, LinkRatioTriangle):
        from .link_ratio import validate_editor

        validate_editor(block, path, seen)
    elif isinstance(block, _LinkRatioResults):
        validate_evidence(block.source.initial.results, path, seen)
    elif isinstance(block, _LinkRatioApriori):
        if block.source.controls is None:
            raise ValueError(f"{path}: a priori editing requires LinkRatioControls")
    elif isinstance(block, _LinkRatioEmergence):
        if not block.source.separate_emergence:
            raise ValueError(f"{path}: an emergence block requires separate_emergence=True")
    elif isinstance(block, View):
        _identifier(block.id, path)
        if block.id in seen:
            raise ValueError(f"{path}: duplicate block identifier {block.id}")
        seen.add(block.id)
        if not callable(block.provider):
            raise ValueError(f"{path}: provider must be callable")
        keys = []
        for control in block.controls:
            _identifier(control.key, path)
            if type(control.presentation) is not str or control.presentation not in (
                "select",
                "segmented",
            ):
                raise ValueError(
                    f"{path}: control presentation must be select or segmented"
                )
            if (
                not control.options
                or any(type(v) is not str for v in control.options)
                or len(set(control.options)) != len(control.options)
            ):
                raise ValueError(f"{path}: options must be unique stable strings")
            keys.append(control.key)
        if len(set(keys)) != len(keys):
            raise ValueError(f"{path}: duplicate control key")
        try:
            validate_choices(block, {c.key: c.default for c in block.controls})
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
    elif isinstance(block, Grid):
        weights = block.column_percentages
        if (
            len(weights) != len(block.blocks)
            or not weights
            or any(
                type(v) not in (int, float) or not math.isfinite(v) or v <= 0
                for v in weights
            )
            or not math.isclose(sum(weights), 100)
        ):
            raise ValueError(
                f"{path}: Grid percentages must be positive and sum to 100"
            )
        for i, child in enumerate(block.blocks):
            validate_evidence(child, f"{path}/children/{i}", seen)
    elif isinstance(block, TableSurface):
        if type(block.triangular) is not bool or type(block.amount_unit) is not str:
            raise ValueError(f"{path}: invalid table geometry/unit")
        if block.number_decimals is not None and (
            type(block.number_decimals) is not int or not 0 <= block.number_decimals <= 15
        ):
            raise ValueError(f"{path}: number_decimals must be None or an integer from 0 to 15")
        if block.color_scale is not None:
            if type(block.color_scale) is not str or block.color_scale != "column":
                raise ValueError(f"{path}: color_scale must be None or column")
            if not block.triangular:
                raise ValueError(f"{path}: color_scale requires a triangle")
        if (
            type(block.amount_scale) not in (int, float)
            or not math.isfinite(block.amount_scale)
            or block.amount_scale <= 0
        ):
            raise ValueError(f"{path}: amount_scale must be finite and positive")
        validate_evidence(block.table, path, seen)
        keys = [column.key for column in block.table.columns]
        if block.triangular:
            try:
                years = [int(row[keys[0]]) for row in block.table.rows]
                ages = [int(k) for k in keys[1:]]
                if (
                    years != sorted(set(years))
                    or ages != sorted(set(ages))
                    or any(v <= 0 for v in ages)
                ):
                    raise ValueError()
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise ValueError(
                    f"{path}: triangle needs chronological distinct UWYs and ages"
                ) from exc
        from decimal import Decimal

        import pandas as pd

        unavailable = block.unavailable_cells
        if type(unavailable) is not tuple or any(
            type(cell) is not tuple or len(cell) != 2 or any(type(k) is not str for k in cell)
            for cell in unavailable
        ):
            raise ValueError(f"{path}: unavailable_cells must be a tuple of (UWY, age) string pairs")
        if unavailable and not block.triangular:
            raise ValueError(f"{path}: unavailable_cells requires a triangle")
        if len(set(unavailable)) != len(unavailable):
            raise ValueError(f"{path}: unavailable_cells must be unique")
        details = block.cell_details
        if details is not None and (not block.triangular or not isinstance(details, Mapping)):
            raise ValueError(f"{path}: cell_details requires a triangle and a mapping")
        rows_by_year = {str(row[keys[0]]): row for row in block.table.rows} if unavailable or details else {}
        numeric_keys = {c.key for c in block.table.columns[1:] if c.value_format != "text"}
        for year, age in unavailable:
            if year not in rows_by_year or age not in numeric_keys:
                raise ValueError(f"{path}: unavailable_cells must name existing numeric triangle cells")
            value = rows_by_year[year].get(age)
            if not (value is None or value is pd.NA or (isinstance(value, (float, Decimal)) and math.isnan(value))):
                raise ValueError(f"{path}: unavailable_cells must contain missing values")

        for cell, detail in (details or {}).items():
            if type(cell) is not tuple or len(cell) != 2 or any(type(k) is not str for k in cell):
                raise ValueError(f"{path}: cell_details keys must be (UWY, age) string pairs")
            year, age = cell
            value = rows_by_year.get(year, {}).get(age)
            if (
                age not in numeric_keys or value is None or value is pd.NA
                or (isinstance(value, (float, Decimal)) and math.isnan(value))
            ):
                raise ValueError(f"{path}: cell_details requires observed numeric cells: {cell!r}")
            if not isinstance(detail, DataTable):
                raise ValueError(f"{path}: cell_details values must be DataTables: {cell!r}")

        for row in block.table.rows:
            missing = False
            for column in block.table.columns:
                value = row.get(column.key)
                if block.triangular and column.key != keys[0]:
                    if (
                        value is None
                        or value is pd.NA
                        or (isinstance(value, (float, Decimal)) and math.isnan(value))
                    ):
                        if (str(row[keys[0]]), column.key) not in unavailable:
                            missing = True
                        elif missing:
                            raise ValueError(f"{path}: future cells must form a trailing region")
                    elif missing:
                        raise ValueError(
                            f"{path}: future cells must form a trailing region"
                        )
                if column.value_format == "amount" and value is not None:
                    try:
                        scaled = value / (
                            Decimal(str(block.amount_scale))
                            if isinstance(value, Decimal)
                            else block.amount_scale
                        )
                        if not math.isfinite(scaled):
                            raise ValueError()
                    except (TypeError, ValueError, OverflowError) as exc:
                        # pandas NA/NaN are missing, not false zero.
                        import pandas as pd

                        if not pd.isna(value):
                            raise ValueError(
                                f"{path}: invalid/scaling-overflow table value"
                            ) from exc
    elif isinstance(block, (DataTable, PlotlyFigure)):
        _identifier(block.id, path)
        if block.id in seen:
            raise ValueError(f"{path}: duplicate block identifier {block.id}")
        seen.add(block.id)
        if isinstance(block, PlotlyFigure):
            if block.style_policy not in ("dashboard", "preserve"):
                raise ValueError(f"{path}: unknown figure style policy")
            go.Figure(block.figure)
        else:
            keys = [c.key for c in block.columns]
            if not keys or len(set(keys)) != len(keys):
                raise ValueError(
                    f"{path}: table column keys must be nonempty and unique"
                )
            if any(
                c.value_format not in ("text", "number", "amount", "percent")
                for c in block.columns
            ):
                raise ValueError(f"{path}: unknown table format")
            from decimal import Decimal

            import pandas as pd

            for row in block.rows:
                for column in block.columns:
                    value = row.get(column.key)
                    if (
                        column.value_format == "text"
                        or value is None
                        or value is pd.NA
                        or (isinstance(value, (float, Decimal)) and math.isnan(value))
                    ):
                        continue
                    try:
                        valid = not isinstance(value, bool) and math.isfinite(value)
                        if valid and column.value_format == "percent":
                            # Both Python and AG Grid/d3 multiply the serialized
                            # fraction by 100; finite input alone is insufficient.
                            valid = math.isfinite(float(value) * 100)
                    except (TypeError, ValueError, OverflowError):
                        valid = False
                    if not valid:
                        raise ValueError(f"{path}: invalid numeric evidence")
    elif isinstance(block, MetricGrid):
        if any(
            m.value_format not in ("text", "number", "amount", "percent")
            for m in block.metrics
        ):
            raise ValueError(f"{path}: unknown metric format")
    elif not isinstance(block, (KeyValueList, TextBlock)):
        raise ValueError(f"{path}: unsupported block {type(block).__name__}")


def walk_blocks(blocks):
    from .blocks import Grid

    for block in blocks:
        yield block
        if isinstance(block, Grid):
            yield from walk_blocks(block.blocks)


def validate_dashboard(
    dashboard: Dashboard, calculation: Calculation | None = None
) -> dict[str, View]:
    if not isinstance(dashboard, Dashboard) or not dashboard.pages:
        raise ValueError("Dashboard must contain at least one page")
    seen = set()
    page_ids = set()
    views = {}

    editors, results, apriori, emergence = {}, {}, {}, {}

    for page in dashboard.pages:
        path = f"pages/{page.id}"
        _identifier(page.id, path)
        if page.id in page_ids:
            raise ValueError(f"{path}: duplicate page identifier")
        page_ids.add(page.id)
        for i, block in enumerate(page.blocks):
            validate_evidence(block, f"{path}/blocks/{i}", seen)
        for block in walk_blocks(page.blocks):
            if isinstance(block, View):
                views[block.id] = block
            elif isinstance(block, LinkRatioTriangle):
                editors[block.id] = block
            elif isinstance(block, _LinkRatioResults):
                if block.source.id in results:
                    raise ValueError("Place only one results block per LinkRatioTriangle")
                results[block.source.id] = block.source
            elif isinstance(block, _LinkRatioApriori):
                if block.source.id in apriori:
                    raise ValueError("Place only one a priori block per LinkRatioTriangle")
                apriori[block.source.id] = block.source
            elif isinstance(block, _LinkRatioEmergence):
                if block.source.id in emergence:
                    raise ValueError("Place only one emergence block per LinkRatioTriangle")
                emergence[block.source.id] = block.source
    if editors.keys() != results.keys() or any(editors[key] is not results[key] for key in editors):
        raise ValueError("Place each LinkRatioTriangle with its matching results block")
    configured = {key: block for key, block in editors.items() if block.controls is not None}
    if configured.keys() != apriori.keys() or any(configured[key] is not apriori[key] for key in configured):
        raise ValueError("Place each controlled LinkRatioTriangle with its matching a priori block")
    separate = {key: block for key, block in editors.items() if block.separate_emergence}
    if separate.keys() != emergence.keys() or any(separate[key] is not emergence[key] for key in separate):
        raise ValueError("Place each separated emergence block with its matching LinkRatioTriangle")
    if calculation is not None:
        _identifier(calculation.id, "calculation")
        if type(calculation.position) is not str or calculation.position not in (
            "before",
            "after",
        ):
            raise ValueError("calculation: position must be before or after")
        if calculation.page_id and calculation.page_id not in page_ids:
            raise ValueError("calculation: page_id must name an existing page")
        if not callable(calculation.calculate):
            raise ValueError("calculation: calculate must be callable")
        keys = [f.key for f in calculation.inputs]
        if not keys or len(set(keys)) != len(keys):
            raise ValueError("calculation: input keys must be unique and nonempty")
        import math

        for field in calculation.inputs:
            _identifier(field.key, "calculation")
            if (
                any(
                    type(v) not in (int, float) or not math.isfinite(v)
                    for v in (field.minimum, field.maximum, field.step)
                )
                or field.minimum >= field.maximum
                or field.step <= 0
            ):
                raise ValueError("calculation: invalid numeric bounds or step")
        validate_assumptions(
            calculation, {f.key: f.default for f in calculation.inputs}
        )
        validate_context(calculation.initial_context)
    return views
