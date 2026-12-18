# Authoring analytical applications

Start with the [user documentation](docs/index.md) for worked examples, task guides and the public API reference. This page retains the original authoring notes and links for maintainers.

## Start with the example

`source/reserving_studio_dashboard/examples/reference.py` composes eight analytical pages and a Components gallery. Start at `build_dashboard()`. `reference_data.py` contains independently callable preparation functions for incurred/premium trackers, triangles, link ratios, emergence and actual-versus-expected evidence. The numerical sensitivity function is in `sensitivity.py`. Details contains analytical assumptions and portfolio totals, Results contains the native records grid, and Components contains the ultimate-selection example and reusable block samples. The interface does not change the documented synthetic fixture or turn fixed reference spreads into fitted uncertainty.

Run `python -m reserving_studio_dashboard.examples.reference --port 8050` in an environment where this package is installed, then open http://127.0.0.1:8050. The console command `reserving-studio-dashboard --port 8050` is equivalent. Stop/restart the process after installing an updated package.

Install from the project directory with the same interpreter used to launch: `python -m pip install --upgrade -e .`. Run this on the actual launch machine, not a different container sharing the files. An editable install picks up source changes on restart; dependency changes still need installation. Use separate host and container virtual environments rather than assuming their interpreter versions or package directories match.

## Pages and building blocks

Compose from the outside in: **`Dashboard` → `Page` → blocks**. Use a page for a task the analyst recognizes, such as inspecting data, fitting development, or reviewing results. Use blocks for the evidence or interaction that belongs on that page. A page is a navigation and layout boundary, not a model or a callback module. Start with blocks in reading order; use `Grid` only when two pieces of evidence need to sit next to each other.

| If the analyst needs to… | Use… |
| --- | --- |
| Read or compare supplied evidence | `DataTable`, `triangle()`, `PlotlyFigure`, `MetricGrid`, `KeyValueList` or `TextBlock` |
| Explore a year, measure or display basis without fitting again | `View` with a `ViewResult` provider, or `development_tracker()` |
| Apply a batch of numerical assumptions explicitly | `Calculation` with ordinary Python inputs and a **Calculate** action |
| Exclude or restore a link ratio and refit after the edit | `LinkRatioTriangle` with one Python fit function |

`KeyValueList("Snapshot context", (("Valuation", "2026-09-30"), ...))` and `TextBlock("Assumptions & interpretation", ("First paragraph", ...))` share the same full-width card renderer. Choose labelled values or paragraphs for the content, not a different frontend component for the frame. Place either directly on a Page for full width; use Grid only when you deliberately want columns.

The author supplies the evidence, units, assumptions and ordinary Python functions. Dashboard owns native controls, callback registration, component identities, loading/error presentation, shared styles and chart resizing. Return evidence descriptions from providers, not new widgets or nested interactive workflows.

For a specialised workflow interaction not covered by the standard blocks, `create_app(..., page_panels={"page-id": component})` appends a native Dash component to a named page. The consumer owns that panel's unique IDs, callbacks, state and tests. Use standard blocks for the evidence the toolkit already renders.

Short mutually exclusive controls can use `Choice(..., presentation="segmented")` for native radio choices styled as a segmented switch. The default `"select"` presentation remains a dropdown; both use the same validated values and provider lifecycle. Authors choose the presentation, not HTML, CSS or callbacks. See `DESIGN.md` for the shared visual policy.

## Standard data-fed tracker

`development_tracker(id, title, provider, years=..., controls=...)` returns a View. It creates the UWY selector, chart, highlighting and navigator. The author does not manage trace indices or encoded figure-state keys.

When navigator evidence is unchanged, the tracker updates the mounted chart and selection in place without a loading overlay. If the provider changes navigator evidence, the framework sends a coherent replacement. Superseded responses do not update the view. Authors use the same provider in both cases.

The provider receives `(choices, context)` and returns `TrackerData`:

- Positive ascending `ages` and explicit `x_label` units.
- One `TrackerSeries` for every declared underwriting year.
- `y_label` and `y_format` describing the plotted measure.
- Optional supplied reference and paired lower/upper bounds, with their labels.

Each series supplies `uwy`, chart values, a primary navigator value, optional ratio and aligned sparkline histories. Missing observations remain missing, never zero. Year order determines navigator order. The toolkit validates coordinates, cohorts and finite display values; your function determines the actual numerical meaning, denominators and uncertainty.

Omit `reference`, `lower` and `upper` when they do not apply to the selected basis. The reference application's absolute tracker mode does exactly this. Relative mode exposes fixed ±8%, ±12% and ±16% reference spreads; they are not probability coverage. Mini-histories fit their observed span horizontally, so future padding does not compress recent cohorts into a few pixels; internal unknown observations still split paths. Compare amounts and development duration using the main chart, not independently fitted sparkline coordinates.

See `prepare_incurred_tracker()` for a runnable data-only provider. `functools.partial` can bind fixed inputs while the framework supplies choices/context.

## Custom figures

A generic View provider may return `PlotlyFigure` evidence from an ordinary Plotly builder. The reference emergence page demonstrates this path.

- `style_policy="dashboard"` applies shared template/font/title/margin/legend defaults. Default mapped trackers apply selected-cohort highlighting.
- `style_policy="preserve"` retains authored chart semantics and style, including title, axes, ranges, colours, widths, margins and legend, even through mapped rendering. Mapping validation still applies. The frame owns responsive physical dimensions and stable UI revision.

The renderer clones figures rather than mutating shared inputs. Custom builders must reserve readable legend/axis/toolbar space. Standard and custom paths use the same loading, error and callback lifecycle.

## Tables, triangles and metrics

`triangle(table, amount_scale=..., amount_unit=...)` gives a neutral chronological table with cell borders, sticky headings, future blanks and display-only scaling. A single visible title identifies the table. Optional `color_scale="column"` compares values independently within development columns; neither reference triangle enables it. Use `number_decimals=3` for readable link ratios without changing amount/percentage formatting.

Triangles use semantic HTML tables, not Plotly. If the reader needs one triangle at a time, put the quantity and basis choices in one `View` and return just the selected triangle. Use a segmented choice for a short basis toggle and a dropdown for quantity.

HTML triangles and AG Grid share the `--da-table-*` CSS tokens for font, header, rules, and corner radius. Change those values in `source/reserving_studio_dashboard/assets/styles.css`; retain renderer-specific scrolling, editing and sorting.

Derived ratios can be unavailable inside an observed region, for example when a denominator is zero. Declare those exact missing coordinates with `unavailable_cells=(("2020", "6"), ...)`: they display an em dash and an Unavailable tooltip. Ordinary missing future cells stay blank, and the trailing-future validation remains enforced. The reference's `triangle_analysis_view()` derives these declarations from the observation mask rather than guessing from empty cells.

Ordinary `DataTable`/`TableColumn` evidence uses Dash AG Grid Community with native Quartz theming, sorting, filtering and resizable flex-width columns. Minimum widths preserve readability and internal scrolling on narrow screens. `MetricGrid`/`Metric` provides headline values. Supply explicit formats and units; keep raw amounts unchanged.

To offer a checkbox filter on a categorical **record** column, pass `TableColumn("status", "Status", filter="values")`. Open the filter from the column header. Typing a non-empty search replaces the selection with case-insensitive substring matches and filters the table immediately. A search with no matches shows no rows. You can refine the selection with the checkboxes; **Select all** changes only the visible options. Press **Enter** in the search box to close the popup. Clearing the search reveals all options without changing the selected values; **Reset** clears both the search and this column's filter. Missing values and empty strings appear together as **(Blanks)**; zero stays separate.

Use this for columns with a manageable number of distinct values. The list includes all values in the table, even when other column filters hide some rows. If rows are replaced while a filter is active, only the previously selected values pass until you change or reset the selection. This is a browser-only display filter: it does not recalculate other dashboard results. Unconfigured columns keep their existing filters; numeric columns and development triangles do not use the checklist. No Enterprise licence is required.

## Editable link-ratio triangle

Use `LinkRatioTriangle` on the fitting page and place `editor.results_block()` once, on that page or a separate Results page. It reuses the standard triangle renderer, Plotly figure and records grid. Unlike a tracker selection, an exclusion changes the numerical assumptions.

```python
from reserving_studio_dashboard import Dashboard, LinkRatioTriangle, Page, create_app, triangle

# Application code supplies ratio_table, editable_cells, baseline and fit.
editor = LinkRatioTriangle(
    triangle(ratio_table, number_decimals=4),
    editable_cells,  # e.g. (("1995", "3"),); age key "3" can have the label "3–6"
    baseline,        # LinkRatioFit for the starting exclusions (empty by default)
    fit,             # fit(drops: tuple[tuple[str, str], ...]) -> LinkRatioFit
)
app = create_app(Dashboard("Quarterly reserving", "Sample", (
    Page("chainladder", "Chainladder", [editor]),
    Page("results", "Results", [editor.results_block()]),
)))
```

- `editable_cells` names observed numeric cells by underwriting year and development-column key. Keep non-editable observations, unavailable ratios and future cells distinct. If starting with pre-existing exclusions, pass `initial_drops=` and supply the matching baseline; rendering the block does not call `fit`.
- The fit function receives the **complete exclusion set**, not just the last click. Return one `LinkRatioFit(factors, tail_multiplier, emergence, results)`: a mapping of labelled factor rows (e.g. `LDF` and `Tail`), the tail multiplier, a `PlotlyFigure` and a `DataTable`. Factor rows align with the triangle's development columns; keep their labels, the evidence IDs and the Results column definitions stable across fits.
- Dashboard marks the clicked cell immediately, validates the submitted coordinates and runs one fit per submitted set. Only the latest request can replace the fitted rows, tail, chart and Results. Keep the header compact: give the table a short title, put development units in column labels, and add a description only if it conveys essential context. The tail multiplier sits beside the title. The triangle does not show a fitting banner; errors appear below it and the last good evidence remains visible. Edits are local to the browser tab and reset on reload. Session persistence, actuarial validation and calculation stay with the application; this block adds no engine, worker or preview fit.

### Link Chainladder, BF and Results

For an in-memory working session, pass `controls=LinkRatioControls(choices, tail_ages, apriori)` and mount `editor.apriori_block()` on a BF page alongside the existing Chainladder and Results blocks. Use increasing development-age keys and include all observed cells eligible for whole-row exclusion. The computed **LDF** and **Tail** rows appear below the observed ratios; they accept the tail-fit ages and a single attachment age, respectively.

To move the chart out of the triangle block, pass `separate_emergence=True` and place `editor.emergence_block()` once on an Emergence page. It uses the same fitted result; opening the page does not run another fit.

The fit function now receives a `LinkRatioDraft` (drops, control choices, tail-fit ages, optional attachment age and a priori loss ratios as fractions). It returns the fitted evidence and, if needed, appends `projected_columns` and their factor values after the observed columns. The consumer defines tail semantics and handles the fit. Return both Results tables keyed by `uwy`, with a `method` column (`CL` or `BF`), and `method_values[uwy][method]` containing the precomputed selected columns for each method. Dashboard changes the selection or absolute/relative view without calling the fit function again. Neither state persists after reload.

## Calculations and state

`Calculation` takes `NumberInput` definitions, an ordinary `calculate(assumptions)` function and initial context. `page_id` places the form on a chosen page; otherwise the form is global. Keyword-only `position="after"` places the form after the analytical evidence; the default `"before"` retains top placement. Input edits mark unapplied changes. Only Calculate runs the numerical function; display selections consume the last approved result.

Failures retain previous results. Each rendered View exposes its revision in `data-result-revision`, not as a repeated visual badge. Calculation feedback stays next to the form. Independent view callbacks are not a single cross-page transaction.

Context must be finite, bounded JSON suitable for browser disclosure. Signatures are not encryption. Do not put credentials or full numerical models in browser state. Definitions are shallowly frozen; treat nested inputs and captured provider state as read-only after application construction.

## Testing

Run the Dash suite with `python -m pytest -q` in the test environment. Browser tests use temporary loopback servers and close them afterward. Review actual rendered chart/table/focus geometry, not just DOM existence or successful callbacks. Evidence belongs in `build/verification/`.

The reference uses grouped tracker controls/context, compact in-paper legends and faint historical cohorts. Custom preserved charts keep their authored styling. Accounting negatives, latest-observed table emphasis and compact magnitude badges retain raw values and exact accessible amounts. Shared styling is in `source/reserving_studio_dashboard/assets/styles.css`; authors do not maintain separate CSS for each example.
