# Authoring analytical applications

## Start with the example

`source/dash_examples/reference.py` composes eight analytical pages and a Components gallery. Start at `build_dashboard()`. `reference_data.py` contains independently callable preparation functions for incurred/premium trackers, triangles, link ratios, emergence and actual-versus-expected evidence. The numerical sensitivity function is in `dash_examples/studio.py`. Details contains analytical assumptions and portfolio totals, Results contains the native records grid, and Components contains the ultimate-selection example and reusable block samples. The interface does not change the documented synthetic fixture or turn fixed reference spreads into fitted uncertainty.

Run `python -m dash_examples.reference --port 8050` in an environment where this package is installed, then open http://127.0.0.1:8050. The console command `actuarial-reference --port 8050` is equivalent. Stop/restart the process after installing an updated package.

Install from the project directory with the same interpreter used to launch: `python -m pip install --upgrade -e .`. Run this on the actual launch machine, not a different container sharing the files. An editable install picks up source changes on restart; dependency changes still need installation. Use separate host and container virtual environments rather than assuming their interpreter versions or package directories match.

## Composition

- `Dashboard`: application identity and pages.
- `Page`: one navigation destination with blocks and an optional description.
- `View`: title, choices and an ordinary provider function for an interactive block.
- `ViewResult`: figures, tables, metrics and optional linked evidence returned together.
- `Calculation`: explicit numerical inputs, action and initial approved result context.
- `Grid`: weighted layout of composable children.

`KeyValueList("Snapshot context", (("Valuation", "2026-09-30"), ...))` and `TextBlock("Assumptions & interpretation", ("First paragraph", ...))` share the same full-width card renderer. Choose labelled values or paragraphs for the content, not a different frontend component for the frame. Place either directly on a Page for full width; use Grid only when you deliberately want columns.

The framework owns native controls, callback registration, component identities, loading/error presentation, shared styles and chart resizing.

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

Derived ratios can be unavailable inside an observed region, for example when a denominator is zero. Declare those exact missing coordinates with `unavailable_cells=(("2020", "6"), ...)`: they display an em dash and an Unavailable tooltip. Ordinary missing future cells stay blank, and the trailing-future validation remains enforced. The reference's `triangle_analysis_view()` derives these declarations from the observation mask rather than guessing from empty cells.

Ordinary `DataTable`/`TableColumn` evidence uses Dash AG Grid Community with native Quartz theming, sorting, filtering and resizable flex-width columns. Minimum widths preserve readability and internal scrolling on narrow screens. `MetricGrid`/`Metric` provides headline values. Supply explicit formats and units; keep raw amounts unchanged.

## Calculations and state

`Calculation` takes `NumberInput` definitions, an ordinary `calculate(assumptions)` function and initial context. `page_id` places the form on a chosen page; otherwise the form is global. Keyword-only `position="after"` places the form after the analytical evidence; the default `"before"` retains top placement. Input edits mark unapplied changes. Only Calculate runs the numerical function; display selections consume the last approved result.

Failures retain previous results. Each rendered View exposes its revision in `data-result-revision`, not as a repeated visual badge. Calculation feedback stays next to the form. Independent view callbacks are not a single cross-page transaction.

Context must be finite, bounded JSON suitable for browser disclosure. Signatures are not encryption. Do not put credentials or full numerical models in browser state. Definitions are shallowly frozen; treat nested inputs and captured provider state as read-only after application construction.

## Testing

Run the Dash suite with `PYTHONPATH=source python -m pytest -q` in the test environment. Browser tests use temporary loopback servers and close them afterward. Test static/Panel components explicitly in their appropriate environment. Review actual rendered chart/table/focus geometry, not just DOM existence or successful callbacks. Evidence belongs in `build/verification/`.

The reference uses grouped tracker controls/context, compact in-paper legends and faint historical cohorts. Custom preserved charts keep their authored styling. Accounting negatives, latest-observed table emphasis and compact magnitude badges retain raw values and exact accessible amounts. Shared styling is in `source/dash_dashboard/assets/styles.css`; authors do not maintain separate CSS for each example.
