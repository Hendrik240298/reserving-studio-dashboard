# Build a review page

A `Page` is a navigation destination, not a model or callback module. Start with blocks in reading order. Wrap them in a `Grid` only when two pieces of evidence need to sit side by side. Use a static block for evidence that never changes while the app is open. Use a `View` when the analyst needs to choose what evidence to see.

For a complete example of placing blocks beside and below one another, see [Compose pages with rows and columns](#compose-pages-with-rows-and-columns). For a list of the available blocks and when to choose each one, see the [integration guide](integration.md#choose-a-building-block).

## Show records from a DataFrame

`DataTable` accepts a sequence of row mappings rather than a DataFrame. Select the columns deliberately before creating records: every declared column value can go to the browser. The following app shows a Community grid; no AG Grid Enterprise licence is required. Use the Python environment from the [quickstart](quickstart.md#install) for the examples on this page. Run one at a time: they all use [127.0.0.1:8050](http://127.0.0.1:8050). Stop each app with Ctrl+C before starting another.

Save the Python block as `records.py`.

```python
import pandas as pd

import reserving_studio_dashboard as rsd

frame = pd.DataFrame({
    "uwy": ["2022", "2023", "2024"],
    "status": ["Accepted", "Review", None],
    "change_eur": [12_500, 0, None],
    "loss_ratio": [0.625, 0.0, None],
})
columns = [
    rsd.TableColumn("uwy", "UWY"),
    rsd.TableColumn("status", "Status", filter="values"),
    rsd.TableColumn("change_eur", "Change (EUR)", "amount"),
    rsd.TableColumn("loss_ratio", "Loss ratio", "percent"),
]
shown = frame[[column.key for column in columns]].astype(object)
rows = shown.where(shown.notna(), None).to_dict(orient="records")
records = rsd.DataTable("records", "Portfolio results", columns, rows)
app = rsd.create_app(rsd.Dashboard("Results review", "Synthetic motor", [
    rsd.Page("results", "Results", [records]),
]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

```sh
python records.py
```

The first loss ratio displays as `62.5%`, the second as `0.0%`, and the third as a dash. Numeric filters operate on the underlying values: use `0.625`, not `62.5`, for the first loss ratio. Do not pass preformatted strings to numeric columns.

### Filter a categorical column

Open the **Status** filter from its column header and type `review`. The grid immediately shows only 2023. A non-empty search replaces that column's selection with case-insensitive substring matches. You can refine it with the checkboxes; **Select all** changes only the visible options. **Enter** closes the popup. Clearing the search shows all options without changing the selection; **Reset** clears both the query and the column filter.

The list uses all rows in the grid, even ones hidden by another column filter. Missing values and empty strings share **(Blanks)**; zero stays separate. If the underlying rows change while the filter is active, only previously selected values pass until you change or reset the selection. Use `filter="values"` for text columns with a manageable number of categories. It filters displayed records only, not the data used by other blocks or by your model.

## Show an ordered development triangle

Use `triangle(DataTable(...))` for a chronological, non-sortable triangle rather than a record grid. The first column holds unique, ascending underwriting years (UWYs). Each later column has an increasing positive integer age encoded as a string key, such as `"12"`, with a label such as `"12 months"` or `"12–24"`. Pick one convention for factor column keys and use it consistently in your provider, labels and edit coordinates.

Use `None` for unobserved values; ordinary missing cells must form a trailing region in each row. An observed ratio can still be undefined, for example if the earlier cumulative amount is zero. Keep that value `None` and declare its `(UWY, age-key)` in `unavailable_cells=(("2023", "24"),)`. It shows a dash instead of the blank used for future periods. `amount_scale` divides only the displayed amount; set `amount_unit` to match. `number_decimals` controls `"number"` columns only. Optional `color_scale="column"` compares observed values within each development column, not across the whole triangle.

The [quickstart](quickstart.md) has a complete amount-triangle app. To show input records behind a value, [add cell details](#add-cell-details-to-a-triangle). For editable observations, use the [link-ratio workflow](edit-link-ratios.md) instead.

## Compare development by underwriting year

`development_tracker()` is a `View` that builds the chart, selector, highlighting and navigator from prepared `TrackerData`. This example changes the highlighted cohort, not the underlying observations. The primary navigator value is the latest observed incurred amount, not the selected ultimate.

Save the Python block as `tracker.py`.

```python
import reserving_studio_dashboard as rsd


def incurred_tracker(_choices, _context):
    return rsd.TrackerData(
        ages=(12, 24),
        series=(
            rsd.TrackerSeries("2023", (80_000, 125_000), 125_000,
                              development=(80_000, 125_000)),
            rsd.TrackerSeries("2024", (90_000, None), 90_000,
                              development=(90_000, None)),
        ),
        x_label="Development age (months)",
        y_label="Cumulative incurred (EUR)",
        y_format=",.0f",
    )


tracker = rsd.development_tracker(
    "incurred", "Incurred development", incurred_tracker,
    years=("2024", "2023"), primary_label="Latest incurred · EUR",
    show_ratio=False, first_sparkline_label="Incurred history",
)
app = rsd.create_app(rsd.Dashboard("Development review", "Synthetic motor", [
    rsd.Page("review", "Review", [tracker]),
]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

```sh
python tracker.py
```

The first year in `years` is selected by default (`2024` here); pass `default_year` to override it. The provider receives a `"uwy"` choice, plus any additional choice keys you declare. Return one series per declared year; vectors align with `ages`, including missing positions. Pass `reference` and, if appropriate, paired `lower` and `upper` bounds on the same basis as the chart. The toolkit does not infer a benchmark, normalization or uncertainty. Compare development durations on the main chart: the navigator sparklines use each series' observed span.

Each native tracker is its own `View`, with independent controls. For a common choice across two charts, use a single `View` that returns a `Grid` of two `PlotlyFigure` blocks; this does not add native tracker navigators. If switching between populations is enough, add a Full / Attritional `Choice` to one native tracker instead. Do not nest trackers inside a `ViewResult`.

## Compose pages with rows and columns

Use a `Page` for each destination in the sidebar. On a page, `blocks` run top to bottom. A `Grid` makes one row: its children appear side by side on a wide screen and stack in the same order on a narrow screen. Put a block directly after a `Grid` to make it full width below that row, or add another `Grid` for a second row. The standard shell uses sidebar navigation rather than horizontal tabs. These layouts need no Dash callbacks, HTML, CSS, or JavaScript in your app.

Save this example as `layout.py`. The **Overview** page puts context on the left and a metric on the right, with a record table below. **Notes** is a separate destination.

```python
import reserving_studio_dashboard as rsd

context = rsd.KeyValueList("Valuation", [("Date", "2024-12-31"), ("Currency", "EUR")])
metrics = rsd.MetricGrid([rsd.Metric("Incurred (EUR)", 205_000, "amount")])
records = rsd.DataTable(
    "portfolio-records", "Incurred by underwriting year",
    [rsd.TableColumn("uwy", "UWY"), rsd.TableColumn("incurred", "Incurred (EUR)", "amount")],
    [{"uwy": "2023", "incurred": 125_000}, {"uwy": "2024", "incurred": 80_000}],
)
overview = rsd.Page("overview", "Overview", [
    rsd.Grid([context, metrics], column_percentages=(40, 60)),
    records,
])
notes = rsd.Page("notes", "Notes", [
    rsd.TextBlock("Review scope", ["All records are synthetic."]),
])
app = rsd.create_app(rsd.Dashboard("Portfolio review", "Synthetic motor", [overview, notes]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

```sh
python layout.py
```

Most layouts can use these same building blocks. Only reach for a native Dash `page_panels` extension if you need a custom control the toolkit does not provide; it is not needed to position standard evidence.

## Add charts, metrics and notes

- Wrap a prepared Plotly figure in `PlotlyFigure`. Use `style_policy="dashboard"` (the default) for shared presentation defaults or `"preserve"` to keep authored styling. The toolkit still manages responsive dimensions. The renderer works on a copy of the input figure.
- When a page's only analytical block is one figure or table — including a `View` that returns one card, the linked `Emergence` page of `LinkRatioTriangle(..., separate_emergence=True)`, or a table on a page without other evidence — the toolkit uses the available viewport height below the page heading and controls. A figure keeps a minimum height of 460 px (500 px at narrow widths), and a table keeps its natural height when shorter than the available space. A longer table sizes to the available height and scrolls internally with its sticky header. Tracker pages, figures paired with metrics or notes, and other mixed or stacked pages keep compact chart sizing. This changes only the rendered frame, not the figure data, authored labels or controls.
- Use `MetricGrid` and `Metric` for totals and ratios. Put units or the denominator in the label or detail. Use `TextBlock` for plain paragraphs and `KeyValueList` for labelled details such as valuation date and currency.
- Group related cards in `Grid(blocks, column_percentages=(50, 50))`. The weights must be positive, match the number of blocks and sum to 100. On narrow screens the blocks stack in reading order.

For evidence that changes, a provider returns `ViewResult(blocks=...)`. Keep the provider focused on preparing evidence. Do not put an interactive `View`, editor, or native Dash widget inside a provider result. For a bespoke interaction that the standard blocks cannot express, pass `page_panels={"page-id": dash_component}` to `create_app()`. The toolkit appends that panel after the page's blocks; you own its component IDs, callbacks and tests.

See the [example gallery](examples.md) for what these blocks look like together and the [API reference](api.md) for signatures and defaults.

## Add cell details to a triangle

Since `0.4.0`, `triangle()` accepts a mapping of `(UWY, development-age key)` to a prepared `DataTable`. Use strings for both keys: `("2023", "24")`, not `("2023", "24 months")`. The detail table's `description` can explain what the rows show. Only observed numeric cells with a mapping entry open a dialog; a zero may have detail, but a future or unavailable cell cannot. No frontend code or separate detail provider is required.

```python
import reserving_studio_dashboard as rsd

triangle_columns = (
    rsd.TableColumn("uwy", "UWY"),
    rsd.TableColumn("12", "12 months", "amount"),
    rsd.TableColumn("24", "24 months", "amount"),
)
prepared = {
    "Cumulative": {
        "total_at_24": 125_000,
        "column": "Cumulative incurred (EUR)",
        "note": "Cumulative incurred by claim through 24 months.",
        "rows": [{"claim": "Synthetic A", "amount": 80_000}, {"claim": "Synthetic B", "amount": 45_000}],
    },
    "Incremental": {
        "total_at_24": 30_000,
        "column": "Movement (EUR)",
        "note": "Signed incurred movements by claim from 12 to 24 months, ranked by absolute movement.",
        "rows": [{"claim": "Synthetic A", "amount": -5_000}, {"claim": "Synthetic B", "amount": 35_000}],
    },
}


def incurred(choices, _context):
    basis = choices["basis"]
    selected = prepared[basis]
    table = rsd.DataTable(
        "incurred", f"{basis} incurred (EUR)", triangle_columns,
        [{"uwy": "2023", "12": 95_000, "24": selected["total_at_24"]}],
    )
    inputs = rsd.DataTable(
        "claim-inputs", "Claim inputs",
        [rsd.TableColumn("claim", "Claim"), rsd.TableColumn("amount", selected["column"], "amount")],
        sorted(selected["rows"], key=lambda row: abs(row["amount"]), reverse=True),
        description=selected["note"],
    )
    return rsd.ViewResult([rsd.triangle(table, cell_details={("2023", "24"): inputs})])


view = rsd.View(
    "claims-view", "Incurred development", incurred,
    controls=[rsd.Choice("basis", "Basis", tuple(prepared), "Cumulative", presentation="segmented")],
)
app = rsd.create_app(rsd.Dashboard("Triangle review", "Synthetic motor", [
    rsd.Page("development", "Development", [view]),
]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

Save as `triangle_details.py`, run `python triangle_details.py`, and open [127.0.0.1:8050](http://127.0.0.1:8050). In **Cumulative**, open **125,000** to see cumulative incurred by claim. Close the dialog (or press **Escape**), switch to **Incremental**, and open **30,000** at the same coordinate to see signed movements. Synthetic B now comes first. The dialog preserves whatever row order you supply; it does not sort or filter interactively. To start from a DataFrame, sort it before the [row conversion](#show-records-from-a-dataframe).

For a static triangle, pass the mapping directly. For a `View`, return the triangle and the matching mapping together, as above. Prepare or group the input rows before serving the app. A click reuses the provider for the displayed choices and approved snapshot, so keep it safe to call again and return prepared evidence rather than refitting or looking up a moving “latest” valuation. The browser receives only the selected cell's input table.
