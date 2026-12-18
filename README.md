# Reserving Studio Dashboard

Build polished actuarial dashboards by composing Python blocks. Explore loss triangles, track development, and review reserving results without writing frontend code for standard layouts and interactions. You supply the data and calculations; the toolkit handles layout, styling, and callbacks.

![Full Reserving Studio dashboard with the page sidebar expanded, the Incurred Tracker chart, and the underwriting-year navigator](docs/images/dashboard-workspace.png)

*The reference dashboard with its navigation sidebar expanded. All screenshots use synthetic data.* [How the tracker is wired](#development-trackers)

[Documentation](docs/index.md) · [Integration guide](docs/integration.md) · [More examples](#examples) · [Install](#install) · [Quickstart](#build-your-first-dashboard)

## Why this toolkit exists

This project started with a dashboard frontend that had grown to roughly 5,000 lines. It worked, but the code was hard to read, change, and maintain.

The goal is for the Python code to read like the dashboard itself: on this page, put a tracker next to a summary, with a table below. A colleague should be able to see what goes where and move or add a standard block without tracing frontend callbacks or changing CSS. The shared frontend code lives in the toolkit, so each dashboard can focus on the analysis.

See [how to compose pages with rows and columns](docs/build-a-review-page.md#compose-pages-with-rows-and-columns) for a runnable example.

## Install

Use Python 3.12 or newer in an activated environment of your choice. Use that same `python` for installation and for running the examples.

**From [GitHub Releases](https://github.com/Hendrik240298/reserving-studio-dashboard/releases):** download the wheel from the release you want, then install the downloaded file. For `v0.4.0`, run this from the directory containing the wheel:

```sh
python -m pip install ./reserving_studio_dashboard-0.4.0-py3-none-any.whl
```

**From source:** run this from the repository root:

```sh
python -m pip install .
```

## Build your first dashboard

From a checkout, run the [minimal example](examples/minimal_dashboard.py):

```sh
python examples/minimal_dashboard.py
```

If you installed only the wheel, save the code below as `minimal_dashboard.py` and run `python minimal_dashboard.py`. Open [localhost:8050](http://127.0.0.1:8050) and switch from **Incurred** to **Paid**. The cumulative triangle redraws without a handwritten callback. Observed zero stays `0`; the unobserved cell stays blank.

```python
import reserving_studio_dashboard as rsd

# Cumulative synthetic claims in EUR at 31 December 2024.
losses = {
    "Incurred": [(80_000, 125_000), (90_000, None)],
    "Paid": [(60_000, 105_000), (0, None)],
}
columns = [rsd.TableColumn("uwy", "UWY")] + [
    rsd.TableColumn(str(age), f"{age} months", "amount") for age in (12, 24)
]


def claims(choices, _context):
    measure = choices["measure"]
    rows = [
        {"uwy": year, "12": at_12, "24": at_24}
        for year, (at_12, at_24) in zip(("2023", "2024"), losses[measure], strict=True)
    ]
    table = rsd.DataTable("claims", f"Cumulative {measure.lower()} claims", columns, rows)
    return rsd.ViewResult(blocks=[rsd.triangle(table, amount_scale=1_000, amount_unit="EUR k")])


measure = rsd.Choice("measure", "Claims", tuple(losses), "Incurred", presentation="segmented")
view = rsd.View("claims-view", "Development triangle", claims, controls=[measure])
page = rsd.Page("development", "Claims development", blocks=[view])
app = rsd.create_app(rsd.Dashboard("Claims development", "Synthetic motor", pages=[page]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

## Explore the reference app

Stop the example with Ctrl+C, then run:

```sh
python -m reserving_studio_dashboard.examples.reference --port 8050
```

The reference app also includes a premium tracker, emergence comparisons, reserving results, and a **Components** page where you can change the ultimate multiplier and apply it explicitly. Take the [reference app tour](docs/examples.md) or [connect your own calculation](docs/connect-a-calculation.md).

## Examples

The **minimal wiring** below focuses on the toolkit calls behind each screenshot. Supply the named inputs from your own data preparation. The snippets use the `rsd` import from the quickstart, which shows how to place blocks in `Page.blocks` and run the app.

### Development trackers

Compare observed incurred development with a pooled reference, and select an underwriting year to highlight its curve. The shaded band is a fixed reference spread, not a confidence interval.

![Close-up of the incurred development tracker with the 2021 underwriting year selected and a fixed reference band](docs/images/incurred-tracker.png)

`prepare_incurred_tracker(choices, context)` is your provider: it returns `rsd.TrackerData` with the cohort series, reference, and band bounds. `underwriting_years` lists the cohort IDs in navigator order. The toolkit supplies the chart and navigator.

```python
tracker = rsd.development_tracker(
    "incurred-tracker", "Incurred development", prepare_incurred_tracker,
    years=underwriting_years,
    primary_label="Incurred · EUR",
    first_sparkline_label="Incurred / ultimate",
)
```

The [reference app](source/reserving_studio_dashboard/examples/reference.py) also wires the Relative/Absolute and reference-spread controls shown above.

### Development triangles

Inspect incurred link ratios by underwriting year and development age. Unobserved cells stay blank.

![Incurred link-ratio triangle with development ages across columns and underwriting years down rows](docs/images/triangle-analysis.png)

`link_ratio_ages` contains the destination ages in months, in ascending order. Each row in `link_ratio_rows` has a `uwy` and string age keys with prepared ratios (`None` for unobserved values).

```python
columns = [rsd.TableColumn("uwy", "UWY")] + [
    rsd.TableColumn(str(age), str(age), "number") for age in link_ratio_ages
]
ratios = rsd.DataTable(
    "incurred-link-ratios", "Incurred link ratios", columns, link_ratio_rows,
)
ratio_triangle = rsd.triangle(ratios, number_decimals=3)
```

See the [reference data preparation](source/reserving_studio_dashboard/examples/reference_data.py) for how the demo derives adjacent-age ratios.

To inspect the inputs behind an observed cell, attach a prepared `DataTable` using `cell_details`. The [runnable drill-down example](docs/build-a-review-page.md#add-cell-details-to-a-triangle) shows how the same cell opens different input tables in cumulative and incremental views.

### Filterable record tables

Review record-level results with sortable columns and optional checkbox filters. In the screenshot, **Accepted** was unchecked in the popup, not preset in Python.

![Synthetic portfolio results table with the Status checklist open and Accepted unchecked](docs/images/record-table.png)

Each row in `portfolio_rows` has `segment`, `uwy`, `change_eur_k` (already in thousands of EUR), and `status`.

```python
records = rsd.DataTable(
    "results", "Portfolio results",
    [
        rsd.TableColumn("segment", "Segment"),
        rsd.TableColumn("uwy", "UWY"),
        rsd.TableColumn("change_eur_k", "Change (EUR k)", "amount"),
        rsd.TableColumn("status", "Status", filter="values"),
    ],
    portfolio_rows,
)
```

### Diagnostic charts and metric cards

Compare actual quarterly incurred with the previous observed quarterly increment, with totals and variance above the chart.

![Actual versus expected incurred by underwriting year, with summary cards for expected, actual, and variance](docs/images/actual-vs-expected.png)

Supply `actual_vs_expected_figure`, a Plotly figure with two bar series and an actual-minus-expected line, plus `actual_total` and `expected_total` in EUR. The block order puts the cards above the chart.

```python
diagnostic_blocks = [
    rsd.MetricGrid([
        rsd.Metric("Actual − expected · EUR", actual_total - expected_total, "amount"),
        rsd.Metric("Expected total · EUR", expected_total, "amount"),
        rsd.Metric("Actual total · EUR", actual_total, "amount"),
    ]),
    rsd.PlotlyFigure(
        "actual-expected-comparison", "Quarterly comparison",
        actual_vs_expected_figure, style_policy="preserve",
    ),
]
```

See the [reference app](source/reserving_studio_dashboard/examples/reference.py) for the full diagnostic, including the percentage detail beneath the variance card.

### Text cards and page layouts

Build a 2×2 layout with two equal-width `Grid` rows. Use `TextBlock` for notes like these, or `KeyValueList` for labelled details. On narrow screens the cards stack in reading order.

![Two aligned rows of cards: Assumptions beside Valuation details, and Interpretation beside Review checklist](docs/images/composed-page.png)

```python
notes = [
    rsd.Grid([
        rsd.TextBlock("Assumptions", [
            "The reference uses observed cohorts only. Unobserved periods stay blank.",
        ]),
        rsd.TextBlock("Valuation details", [
            "The valuation is as of 30 September 2026. Amounts are shown in EUR.",
        ]),
    ], column_percentages=(50, 50)),
    rsd.Grid([
        rsd.TextBlock("Interpretation", [
            "The shaded band shows a fixed reference spread, not a confidence interval.",
        ]),
        rsd.TextBlock("Review checklist", [
            "Compare development in Incurred Tracker, then check individual records in Reserving Results.",
        ]),
    ], column_percentages=(50, 50)),
]
```

Pass `notes` as `Page.blocks`; each `Grid` supplies one row.

### More building blocks

- [Build a review page](docs/build-a-review-page.md): turn prepared data into tables, trackers, charts and cards.
- [Connect a calculation](docs/connect-a-calculation.md): apply numeric assumptions with an explicit Calculate action.
- [Build an editable link-ratio workflow](docs/edit-link-ratios.md): exclude or restore observations and refit with your own Python function.

## Use it in another project

The distribution is `reserving-studio-dashboard`; the Python import is `reserving_studio_dashboard`. To build a source archive and wheel from this checkout:

```sh
python -m pip install build
python -m build --outdir build/wheels
```

Use the default two-step build: it builds the wheel from an unpacked source archive, so leftover files in `build/lib` cannot leak into the wheel.

Install the resulting wheel with `python -m pip install /path/to/the.whl` using the **consumer’s** interpreter. Pin the exact wheel in your consumer’s lock file. No neighboring source tree is required. Keep data preparation and model code in your application and pass ordinary Python functions to the toolkit. The reference app is a local, single-process demo, not a hardened public service.

## Read next

- [Python API reference](docs/api.md): top-level imports, signatures and defaults.
- [Data and runtime](docs/data-and-runtime.md): missing values, units, browser state and runtime limits.
- [Workspace design](DESIGN.md): navigation, controls, analytical density and responsive behaviour.
- [Architecture](ARCHITECTURE.md): responsibilities and state boundaries.
- [Data contract](DATA_CONTRACT.md): calendar, measures, units and missingness.
- [Data policy](DATA_POLICY.md): example and validation inputs.
- [Vision and design principles](docs/vision.md): what should be easy to author and where the toolkit stops.
- [Roadmap](DASHBOARD_TASKS.md): current capabilities and open work.

## Development

See [Develop the toolkit](docs/contributing.md) for the editable install, source map, test commands and packaging checks.

The [documentation](docs/index.md) is plain Markdown. A site renderer is optional; for a MkDocs preview, point `docs_dir` at `docs/` and use `index.md` as the home page. Keep local-only files (such as `docs/consumer-feedback.md`, if present) out of any published site.
