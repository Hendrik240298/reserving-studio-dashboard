# Python API reference

Import the objects below from `reserving_studio_dashboard`. Signatures omit type annotations where the accompanying description gives the contract. `*` marks keyword-only options. This page covers the package's top-level exports, not internal Dash callbacks, CSS classes or fixture utilities.

## Application and views

| Signature | Contract |
| --- | --- |
| `Dashboard(title, segment, pages, valuation="", brand="reserving-studio", description="")` | App metadata and at least one `Page`. Page order sets navigation order and the default destination. |
| `Page(id, label, blocks, title="", description="")` | Sidebar label and ordered evidence. The page header uses `title` when set, otherwise `label`. |
| `create_app(dashboard, *, calculation=None, page_panels=None)` | Validate the definition and return a Dash app without starting a server. An optional `Calculation` is app-wide; `page_panels` maps existing page IDs to native Dash components appended after their blocks. |
| `Choice(key, label, options, default, *, presentation="select")` | Nonempty, unique string options and a default among them. Presentation is `"select"` (dropdown) or `"segmented"`. |
| `View(id, title, provider, controls=(), primary_label="Amount · EUR", show_ratio=True, first_sparkline_label="Development", second_sparkline_label=None)` | `provider(choices, context) -> ViewResult`. The last four options apply to the optional underwriting-year navigator. |
| `ViewResult(blocks=(), rows=(), trace_indices=None)` | One display result. Blocks are evidence only, not nested interactive workflows. Custom navigators supply `TrackerRow` entries matching a `Choice` with key `"uwy"`. A trace mapping uses UWY keys and distinct, valid trace indices with exactly one top-level `PlotlyFigure`. |
| `TrackerRow(uwy, ratio, primary_value, development, secondary_development=(), selected=False)` | Low-level navigator row. `ratio` is a fraction; histories are sparkline values. Live selection follows the `"uwy"` choice, not `selected`. Prefer `development_tracker()` unless you need your own mapped figure. |

Page IDs are unique. Give ID-bearing page blocks unique IDs across the dashboard and evidence inside a single `ViewResult` unique IDs within that result. IDs and control keys start with an ASCII letter and use only ASCII letters, digits, `_` or `-`. Column keys follow the table's own rules.

## Evidence and layout

| Signature | Contract |
| --- | --- |
| `DataTable(id, title, columns, rows, description=None)` | Column declarations and serializable row mappings. Only declared columns display. Direct use renders a sortable, filterable record grid. |
| `TableColumn(key, label, value_format="text", *, filter=None)` | Keys are unique within a table. Formats: `"text"`, `"number"`, `"amount"`, `"percent"`. `filter="values"` opts a text record column into the checkbox filter. |
| `triangle(table, *, amount_scale=1.0, amount_unit="", color_scale=None, number_decimals=None, unavailable_cells=(), cell_details=None)` | Validate and return a chronological `TableSurface`. The scale is a positive finite divisor, `color_scale` is `None` or `"column"`, and `number_decimals` is `None` or an integer from 0 to 15. Unavailable cells are a tuple of distinct `(UWY, age-key)` string pairs naming missing numeric cells. `cell_details` maps the same kind of key to a `DataTable` for an observed numeric cell, displayed in the supplied column and row order. [Drill-down example](build-a-review-page.md#add-cell-details-to-a-triangle). |
| `TableSurface(table, triangular=False, amount_scale=1.0, amount_unit="", *, color_scale=None, number_decimals=None, unavailable_cells=(), cell_details=None)` | Lower-level table wrapper. Prefer `DataTable` directly for records and `triangle()` for triangles. The colour scale, unavailable-cell markers and cell details require triangular rendering. Cell details are read-only and do not belong on `LinkRatioTriangle`. |
| `PlotlyFigure(id, title, figure, description=None, *, style_policy="dashboard")` | `figure` accepts a Plotly figure or figure specification. `"dashboard"` applies shared styling; `"preserve"` retains authored styling inside a responsive frame. |
| `Metric(label, value, value_format="text", detail=None)` | One headline value, using the same formats as table columns; for a rate, pass a fraction. `detail` adds secondary text. |
| `MetricGrid(metrics)` | Responsive group of metrics. |
| `TextBlock(title, paragraphs)` | Title and sequence of plain-text paragraphs. |
| `KeyValueList(title, values)` | Sequence of `(label, value)` string pairs. |
| `Grid(blocks, column_percentages, equal_height=True)` | Responsive row. Positive weights sum to 100 and match the block count. Equal heights are on by default for the desktop row. |

## Prepared development trackers

`development_tracker(id, title, provider, *, years, default_year=None, controls=(), primary_label="Amount · EUR", show_ratio=True, first_sparkline_label="Development", second_sparkline_label=None)` returns a `View`. `years` contains unique nonempty strings in navigator order. The first is selected unless `default_year` is supplied. The function provides the reserved `"uwy"` control; the caller can add other `Choice` controls. `provider(choices, context) -> TrackerData`.

| Signature | Contract |
| --- | --- |
| `TrackerData(ages, series, y_label, y_format="", reference=(), reference_label="Reference", lower=(), upper=(), band_label="Uncertainty", x_label="Development age")` | Positive, finite, strictly increasing ages. Series match all requested years exactly once. Reference and bounds are optional; supply both bounds together with matching gaps and lower ≤ upper. Nonempty vectors align with `ages`. `y_format` is a Plotly/D3 number format such as `".0%"` for fractions. |
| `TrackerSeries(uwy, values, primary_value, ratio=None, development=(), secondary_development=())` | One cohort: chart values, a primary navigator value, optional loss-ratio fraction and optional sparkline histories. Use `None` for gaps. `values` and nonempty histories align with `ages`. |

## Calculations

| Signature | Contract |
| --- | --- |
| `NumberInput(key, label, default, minimum, maximum, step=0.01)` | Finite defaults and bounds with `minimum < maximum`, default within bounds, and positive UI step. |
| `Calculation(id, title, inputs, calculate, initial_context, button_label="Calculate", page_id="", description="", *, position="before")` | Unique input keys. `calculate(assumptions)` takes a dictionary of numeric inputs and returns a finite JSON dictionary no larger than 1,000,000 bytes. An empty `page_id` places the form globally. Position is `"before"` or `"after"` the evidence. |

## Link-ratio workflows

| Signature | Contract |
| --- | --- |
| `LinkRatioTriangle(surface, editable_cells, initial, fit, *, initial_drops=(), controls=None, separate_emergence=False)` | Numeric triangular surface, editable observed cells and a baseline `LinkRatioFit`. `fit(drops)` takes the complete tuple of excluded coordinates, or `fit(draft)` takes a `LinkRatioDraft` when `controls` is set. |
| `LinkRatioFit(factors, tail_multiplier, emergence, results, projected_columns=(), relative_results=None, method_values={})` | `factors` maps labels to aligned numeric or missing values. Supply a tail multiplier or `None`, a `PlotlyFigure` and a `DataTable`. Controlled mode can append projected ages and must supply relative Results and per-UWY CL/BF evidence. `method_values` defaults to a new empty dict. |
| `LinkRatioControls(choices, tail_ages, apriori, *, initial_tail_fit_ages=(), initial_attachment_age=None)` | Additional fit choices, eligible age keys and a UWY-to-loss-ratio mapping (finite nonnegative fractions). Initial tail-fit ages are distinct eligible keys; the attachment age is independently `None` or an eligible key. |
| `LinkRatioDraft(drops, choices, tail_fit_ages, attachment_age, apriori)` | Validated edit passed to the controlled fit. Age keys are strings; `attachment_age` can be `None`. |
| `editor.results_block()` | Required exactly once for each editor. Places its linked results on a page. |
| `editor.apriori_block()` | Required exactly once when `controls` is set. Places the a priori input grid. |
| `editor.emergence_block()` | Required exactly once when `separate_emergence=True`. Places the linked chart on a page. |
| `editor.state_id` | Public store ID for a controlled editor's session state. The store's `data` has `revision` and `draft` for the current draft, `selection` for per-UWY CL/BF overrides, and `applied` with the mounted evidence's `revision`, `draft` and result `evidence` (`Absolute`, `Relative`, `methods`). Current draft edits advance `revision` immediately while `applied` keeps the last mounted fit; a matching successful fit updates `applied`, and failures or superseded responses leave it unchanged. Use this ID with Dash `Input`/`State` for a product-owned finalization button or persistence callback. Compare `revision` and `draft` with `applied` before finalizing; drive the button's pending state from this store independently of the fit response. |

See the [editable workflow](edit-link-ratios.md) for what must stay stable across fits and the expected Results schema.
