# Build an editable link-ratio workflow

`LinkRatioTriangle` lets the analyst exclude or restore observed factors and refit with a Python function you supply. It is separate from `Calculation`: edits request a fit immediately, while results-basis and method selections in the linked workflow display precomputed values. The package does not implement Chainladder, Bornhuetter–Ferguson (BF), or a tail estimator.

## Start with factor exclusions

This standalone example takes a simple mean of the remaining synthetic ratios. The plotted points and records are deliberately small: they illustrate the fit contract, not a reserving method.

Install the toolkit with Python 3.12 or newer as described in the [quickstart](quickstart.md#install). Save the Python block as `edit_link_ratios.py`.

```python
from statistics import mean

import reserving_studio_dashboard as rsd

ratios = {"2022": 1.2, "2023": 1.4}
columns = [rsd.TableColumn("uwy", "UWY"), rsd.TableColumn("12", "12–24 months", "number")]
surface = rsd.triangle(rsd.DataTable(
    "observed-factors", "Observed link ratios", columns,
    [{"uwy": year, "12": ratio} for year, ratio in ratios.items()],
), number_decimals=3)


def fit(drops):
    included = [ratio for year, ratio in ratios.items() if (year, "12") not in drops]
    if not included:
        raise ValueError("At least one observation is required")
    factor = mean(included)
    return rsd.LinkRatioFit(
        factors={"LDF": (factor,)}, tail_multiplier=None,
        emergence=rsd.PlotlyFigure("fit-figure", "Selected factor", {
            "data": [{"x": ["12–24 months"], "y": [factor], "type": "bar"}],
        }),
        results=rsd.DataTable("fit-results", "Fit summary", [
            rsd.TableColumn("factor", "Selected LDF", "number"),
        ], [{"factor": factor}]),
    )


editor = rsd.LinkRatioTriangle(surface, [(year, "12") for year in ratios], fit(()), fit)
app = rsd.create_app(rsd.Dashboard("Link-ratio review", "Synthetic motor", [
    rsd.Page("fit", "Fit", [editor]),
    rsd.Page("results", "Results", [editor.results_block()]),
]))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

Run the file with the same Python environment:

```sh
python edit_link_ratios.py
```

Open [127.0.0.1:8050](http://127.0.0.1:8050). The initial mean is `1.30000` in the fitted row. Exclude the `1.400` observation and the fitted value becomes `1.20000`; the **Results** page displays the same fit at record-table precision. Exclude the other observation too and the fit fails: the previous evidence remains, with an error message. Restore an observation to get a new successful result. Stop the app with Ctrl+C.

Use numeric `"number"` age columns. `editable_cells` contains `(UWY, age-key)` strings and may name only observed numeric cells. The fit receives the **complete** exclusion set as a tuple, not the last click. Supply a baseline and, if applicable, the matching `initial_drops`. In the example, Python computes that baseline explicitly; rendering doesn't call `fit`. Mount exactly one `editor.results_block()` on the same or another page. Keep the chart and Results IDs, Results columns and factor-row labels stable across fits. Each factor row must align with the observed and any projected development columns.

## Add tail controls and linked CL/BF selections

Pass `controls=LinkRatioControls(choices, tail_ages, apriori)` and mount one `editor.apriori_block()` on a page. Use increasing age keys. `tail_ages` names distinct observed triangle column keys. `apriori` maps each UWY to a finite nonnegative loss-ratio fraction such as `0.65`. The grid displays percent units: enter `65` in the grid for a fraction of `0.65` in Python. The fit now receives a `LinkRatioDraft` with `drops`, `choices`, `tail_fit_ages`, `attachment_age` and `apriori`. Set `initial_tail_fit_ages=` and `initial_attachment_age=` on `LinkRatioControls` to restore saved tail fit and attachment selections independently; both default to an empty selection. The consumer defines what those settings mean for the tail fit.

The optional controlled workflow uses `LDF` and `Tail` factor rows for the tail-fit age and attachment controls. Whole-row exclusion applies to that row's editable cells; list every observed cell that the analyst is allowed to exclude. If you append `projected_columns`, their age keys must follow the observed ages in order, and all fitted rows must include those positions.

Supply both an absolute `results` table and a `relative_results` table, with a matching row for each a priori UWY and columns keyed `uwy` and `method` (`"CL"` or `"BF"`). Give each basis its own units, headers and formats; keep that basis's columns stable across fits. Return `method_values[uwy][method]` for **both** methods, with precomputed selected-field values keyed by their Results column keys. A basis or method switch displays your precomputed output without fitting again.

Use distinct keys for method-dependent values in different units, for example `reserve_eur` in the absolute table and `reserve_share` in the relative table. The same method mapping is applied to either basis, so reusing one key for both would overwrite both cells with the same value. The following fragment belongs in a controlled fit, not a standalone app. With synthetic premium of EUR 100,000, one year's mapping could be:

```python
method_values = {
    "2023": {
        "CL": {"reserve_eur": 12_500, "reserve_share": 0.125},
        "BF": {"reserve_eur": 15_000, "reserve_share": 0.15},
    },
}
```

To move the chart to another page, set `separate_emergence=True` and mount one `editor.emergence_block()`. Opening it does not fit again. Results are applied only for the latest matching edit; this is not a promise that an older server computation was cancelled. Drafts and results are in tab memory and reset on reload. If your workflow needs session restore or regulatory audit history, implement it outside this block.

For a product-owned finalization or persistence callback, read `editor.state_id` as a Dash `Input`/`State`. Its `revision` and `draft` advance as soon as an edit is made, while `applied` retains the last mounted fit's `revision`, `draft` and result `evidence`. Disable finalization whenever `state.revision != state.applied.revision` or the drafts differ, and check the same condition again in the server callback; a failed or superseded fit never advances `applied`. `selection` contains the current per-UWY method overrides and changes without refitting. The toolkit does not save session files or call a model itself.

See the [link-ratio API](api.md#link-ratio-workflows) for the exact types and defaults.
