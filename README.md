# Reserving Studio Dashboard

A Python toolkit for actuarial dashboards. Explore loss triangles, track development, and review reserving results using reusable Dash components. You supply the data and calculations; the toolkit handles controls, views, and callbacks.

![Incurred development tracker with a reference band and underwriting-year selector](docs/images/incurred-tracker.png)

*The shaded band is a fixed reference spread, not a confidence interval. All screenshots use synthetic data.*

[More examples](#examples) · [Install](#install) · [Quickstart](#build-your-first-dashboard)

## Install

Use Python 3.12 or newer in an activated environment of your choice. Use that same `python` for installation and for running the examples.

**From GitHub Releases:** download the wheel from the release you want, then install the downloaded file. For `v0.3.0`, run this from the directory containing the wheel:

```sh
python -m pip install ./reserving_studio_dashboard-0.3.0-py3-none-any.whl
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

The reference app also includes a premium tracker, emergence comparisons, reserving results, and a **Components** page where you can change the ultimate multiplier and apply it explicitly. See the [authoring guide](DASH_AUTHORING.md) before wiring in your own model.

## Examples

### Development triangles

Inspect incurred link ratios by underwriting year and development age. Unobserved cells stay blank.

![Incurred link-ratio triangle with development ages across columns and underwriting years down rows](docs/images/triangle-analysis.png)

### Filterable record tables

Review record-level results with sortable columns and optional checkbox filters. This separate example shows a **Status** filter with **Accepted** excluded.

![Synthetic portfolio results table with the Status checklist open and Accepted unchecked](docs/images/record-table.png)

### Diagnostic charts and metric cards

Compare actual quarterly incurred with the previous observed quarterly increment, with totals and variance above the chart.

![Actual versus expected incurred by underwriting year, with summary cards for expected, actual, and variance](docs/images/actual-vs-expected.png)

## Use it in another project

The distribution is `reserving-studio-dashboard`; the Python import is `reserving_studio_dashboard`. To build a source archive and wheel from this checkout:

```sh
python -m pip install build
python -m build --outdir build/wheels
```

Use the default two-step build: it builds the wheel from an unpacked source archive, so leftover files in `build/lib` cannot leak into the wheel.

Install the resulting wheel with `python -m pip install /path/to/the.whl` using the **consumer’s** interpreter. Pin the exact wheel in your consumer’s lock file. No neighboring source tree is required. Keep data preparation and model code in your application and pass ordinary Python functions to the toolkit. The reference app is a local, single-process demo, not a hardened public service.

## Read next

- [Authoring](DASH_AUTHORING.md#pages-and-building-blocks): compose pages, choose evidence blocks and wire an editable link-ratio triangle.
- [Workspace design](DESIGN.md): navigation, controls, analytical density and responsive behaviour.
- [Architecture](ARCHITECTURE.md): responsibilities and state boundaries.
- [Data contract](DATA_CONTRACT.md): calendar, measures, units and missingness.
- [Data policy](DATA_POLICY.md): example and validation inputs.
- [Principles](DASHBOARD_MANIFESTO.md): product and engineering standards.
- [Roadmap](DASHBOARD_TASKS.md): current capabilities and open work.

## Development

```sh
python -m pip install -e '.[test]'
python -m playwright install chromium
python -m ruff check .
python -m pytest -q
```

Generated wheels and test evidence belong under ignored `build/`.
