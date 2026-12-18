# Quickstart

Build a local dashboard that switches a cumulative claims triangle between incurred and paid. The example uses two synthetic underwriting years and needs no data files or handwritten callbacks.

## Install

Use Python 3.12 or newer in an activated environment. Use the same `python` to install and run the toolkit. The distribution is named `reserving-studio-dashboard`; the import is `reserving_studio_dashboard`.

### From a release

Download `reserving_studio_dashboard-0.3.0-py3-none-any.whl` from the [v0.3.0 release](https://github.com/Hendrik240298/reserving-studio-dashboard/releases/tag/v0.3.0). Run this in the download directory:

```sh
python -m pip install ./reserving_studio_dashboard-0.3.0-py3-none-any.whl
```

### From a source checkout

Run this from the repository root:

```sh
python -m pip install .
```

## Run your first app

Save the following as `minimal_dashboard.py` and run `python minimal_dashboard.py`. If you already have the source checkout, run `python examples/minimal_dashboard.py` instead.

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

Open [127.0.0.1:8050](http://127.0.0.1:8050). On **Incurred**, the 2024 row shows `90.00` at 12 months. Switch to **Paid**: that cell becomes `0.00`, while the 24-month cell stays blank. Both amounts are displayed in EUR thousands; the input values are still in EUR. Stop the local app with Ctrl+C.

## What the code does

- `Dashboard` holds the pages. `Page` holds the blocks on one navigation destination.
- `Choice` defines the switch. `View` calls `claims(choices, context)` with the selected string and a context dictionary. There is no `Calculation` here, so the context is empty.
- `claims` returns a `ViewResult` containing the evidence to draw. It selects prepared data; it does not fit a model. `triangle()` chooses chronological table rendering and applies display-only scaling.

Next, [try the full reference app](examples.md) to see these blocks together, or [build a review page](build-a-review-page.md) with your own prepared data. If the demo does not open, see [troubleshooting](data-and-runtime.md#troubleshooting).
