# Reference app and gallery

Install the package, stop any other demo running on port 8050, and run:

```sh
python -m reserving_studio_dashboard.examples.reference --port 8050
```

Open [127.0.0.1:8050](http://127.0.0.1:8050). The installed `reserving-studio-dashboard --port 8050` command launches the same app. The reference app has eight analytical pages and a **Components** gallery. It uses deterministic synthetic data and runs locally.

## What to try

| In the app | Try this |
| --- | --- |
| **Details** | Check the valuation date, units and denominator definitions before comparing other pages. |
| **Triangle Data** | Switch Incurred, GWP (gross written premium), and GEP (gross earned premium) between incremental and cumulative amounts. |
| **Triangle Analysis** | Inspect observed adjacent-age ratios. This page is read-only; the separate [editable workflow](edit-link-ratios.md) shows how to wire an editor. |
| **Emergence Patterns** | Compare plotted cohort histories on an absolute or relative basis. |
| **Reserving Results** | Sort and filter records by UWY. |
| **Actual vs Expected** | Compare quarterly incurred with the previous observed quarter carried forward as a simple expectation. |
| **Incurred Tracker**, **Premium Tracker** | Select an underwriting year in the navigator. Switch the chart basis and watch what happens to the reference and the band. |
| **Components** | Edit the selected ultimate multiplier and click **Calculate**. Compare the updated results with the observed triangle, which has not changed. |

## Read the demo on its own terms

The fixture covers annual underwriting cohorts 2017–2026, quarterly development ages from 3 to 120 months, and a cutoff of September 30, 2026. Loss and premium observations share the same calendar. Relative incurred uses each cohort's selected loss ultimate. Relative GWP and GEP each use the corresponding premium ultimate, not the latest observed premium. The pooled reference includes only cohorts observed at each age and uses ultimate-weighted denominators. Selected loss ratios use ultimate GWP.

The relative incurred tracker shows a fixed ±8%, ±12%, or ±16% reference spread, depending on the selected setting. It does not estimate probability coverage. Absolute trackers show cohort amounts without the relative reference or spread. The model action applies a sensitivity to selected loss ultimates and leaves observed loss and premium histories unchanged. These are demo assumptions, not toolkit defaults.

## Gallery

### Development trackers

![Incurred development chart with the 2021 cohort highlighted and a fixed reference spread](images/incurred-tracker.png)

The navigator highlights one curve without asking the analyst to find its legend entry. See [compare development by underwriting year](build-a-review-page.md#compare-development-by-underwriting-year) for a runnable tracker.

### Development triangles

![Observed link ratios in a chronological triangle with blank future cells](images/triangle-analysis.png)

Use a triangle when chronology matters more than sorting. See [show an ordered development triangle](build-a-review-page.md#show-an-ordered-development-triangle).

### Filterable record tables

![A portfolio records grid with the Status checklist open and Accepted unchecked](images/record-table.png)

The screenshot shows a filter applied by the analyst, not a preset. See [show records from a DataFrame](build-a-review-page.md#show-records-from-a-dataframe) for a copyable example.

### Diagnostic charts and metric cards

![Actual versus expected incurred by UWY, with expected, actual and variance metric cards](images/actual-vs-expected.png)

The app combines summary metrics and a custom Plotly figure. See [add charts, metrics and notes](build-a-review-page.md#add-charts-metrics-and-notes).

### Text cards and page layouts

![Two aligned rows with Assumptions, Valuation details, Interpretation and Review checklist cards](images/composed-page.png)

The two rows use equal-width `Grid` layouts. On narrow screens the cards stack in reading order. Like the record-filter image, this is a standalone component example, not a promise that the packaged demo has that exact layout or filter configuration.

The [repository README gallery](https://github.com/Hendrik240298/reserving-studio-dashboard#examples) provides short wiring snippets for these screenshots. For the reference app's full wiring, start at [`build_dashboard()` in `examples/reference.py`](https://github.com/Hendrik240298/reserving-studio-dashboard/blob/v0.3.0/source/reserving_studio_dashboard/examples/reference.py). `reference_data.py` prepares the evidence, `calendar_data.py` generates the synthetic observations, and `sensitivity.py` supplies the example calculation. These are examples, not required base classes or public modeling interfaces.
