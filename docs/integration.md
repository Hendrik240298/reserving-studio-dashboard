# Use the toolkit in another project

If you are building a dashboard in a separate project, start here. You can choose components and wire a first app without reading toolkit internals.

1. Check the consumer's installed version with `python -m pip show reserving-studio-dashboard`. This guide describes `0.4.0`. Pin the intended release artifact in the consumer; pointing at this repository for documentation does not install or upgrade the package.
2. Import public objects from `reserving_studio_dashboard`, as listed in the [Python API reference](api.md). Compose `Dashboard` → `Page` → blocks, then pass the dashboard definition to `create_app()`. Follow the [quickstart](quickstart.md) for a complete app.
3. Choose the simplest block that does the job. Keep data preparation and model functions in the consumer project. Test the returned evidence in Python, then check one representative interaction in the browser with synthetic data.

For an example with two pages, a side-by-side row and a full-width table, see [Compose pages with rows and columns](build-a-review-page.md#compose-pages-with-rows-and-columns). To work on the package itself, use the [contributor guide](contributing.md).

## Choose a building block

| Need | Use | Contract and limits |
| --- | --- | --- |
| Sort or filter individual records | `DataTable` + `TableColumn` | Supply row mappings, not a DataFrame. `filter="values"` is for text columns. Record filters do not change the model or other blocks. [Records example](build-a-review-page.md#show-records-from-a-dataframe) |
| Inspect a chronological development table | `triangle(DataTable(...))` | Give it ordered UWYs and age columns. Not a sortable record grid. Scaling is display-only. [Triangle rules](build-a-review-page.md#show-an-ordered-development-triangle) |
| Explain a triangle value with its input rows | `triangle(..., cell_details=...)` | Supply a `DataTable` per clickable cell. RSD loads only the selected detail table and keeps the supplied row order. [Drill-down example](build-a-review-page.md#add-cell-details-to-a-triangle) |
| Show a chart, KPI, note or labelled detail | `PlotlyFigure`, `MetricGrid`, `TextBlock`, `KeyValueList` | Supply the evidence yourself. Use `Grid` for items that belong side by side. [Chart and layout guide](build-a-review-page.md#add-charts-metrics-and-notes) |
| Switch the displayed measure, basis or cohort | `View` + `Choice`, or `development_tracker()` for cohorts | `View` calls a Python provider with `(choices, context)` and renders its `ViewResult`. The tracker helper takes a provider returning `TrackerData`. These paths do not call the explicit model calculation. [Tracker example](build-a-review-page.md#compare-development-by-underwriting-year) |
| Apply assumptions only on a button click | `Calculation` + `NumberInput` | `calculate(assumptions)` returns a bounded JSON result dictionary. Views read the last approved context. [Calculation example](connect-a-calculation.md) |
| Refit when a link-ratio or tail assumption changes | `LinkRatioTriangle` | You supply `fit(drops)` or `fit(draft)` and a baseline. Mount the linked Results block. In controlled mode, switching the Results basis or CL/BF method uses precomputed alternatives and does not refit. [Editor workflow](edit-link-ratios.md) |
| Add a bespoke Dash control | `create_app(..., page_panels={...})` | Append a native component to a page. Your app owns the panel's IDs, callbacks and tests. Do not return panels or nested interactive workflows from a `View` provider. [Panel contract](api.md#application-and-views) |

## Check the consumer boundary

- Preserve missing values separately from zero. Pass percentage values as fractions and label the amount unit, denominator and valuation basis. See the [data conventions](data-and-runtime.md#keep-calculation-and-presentation-separate).
- Treat every table, chart trace and signed context sent to the browser as readable. Hidden pages and client-side filtering are not access controls. See [what reaches the browser](data-and-runtime.md#know-what-reaches-the-browser).
- Do not assume a reserving engine, saved sessions, production authentication, background jobs or multi-worker state. If the task needs one of these, plan for it in the consumer instead of relying on undocumented toolkit behavior.

If you give this repository to a coding assistant, point it to this page first. Ask it to check the consumer's version, select the closest documented example, and flag anything the toolkit does not cover before it starts wiring the dashboard.
