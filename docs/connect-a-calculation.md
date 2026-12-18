# Connect a calculation

Use `Calculation` when an assumption should change the model only after an analyst clicks a button. Ordinary `Choice` controls select display evidence; they do not call your `Calculation`. Use an [editable link-ratio triangle](edit-link-ratios.md) instead when an exclusion or tail edit should refit immediately.

## Bind a Python function

This standalone app multiplies a synthetic baseline ultimate of EUR 100,000. The callback returns a small approved result summary. The view reads that summary without recalculating it.

Install the toolkit as described in the [quickstart](quickstart.md#install), then save the Python block as `calculation.py`.

```python
import reserving_studio_dashboard as rsd


def calculate(assumptions):
    return {"ultimate_eur": 100_000 * assumptions["multiplier"]}


def review(_choices, context):
    return rsd.ViewResult(blocks=[rsd.MetricGrid([
        rsd.Metric("Selected ultimate (EUR)", context["ultimate_eur"], "amount"),
    ])])


calculation = rsd.Calculation(
    "sensitivity", "Ultimate sensitivity",
    inputs=[rsd.NumberInput("multiplier", "Multiplier", 1.0, 0.8, 1.4)],
    calculate=calculate,
    initial_context={"ultimate_eur": 100_000},
    page_id="results",
)
app = rsd.create_app(rsd.Dashboard("Ultimate review", "Synthetic motor", [
    rsd.Page("results", "Results", [rsd.View("selection", "Selection", review)]),
]), calculation=calculation)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
```

```sh
python calculation.py
```

Open [127.0.0.1:8050](http://127.0.0.1:8050). The card initially shows `100,000`. Set **Multiplier** to `1.2` and leave the field: the value stays unchanged until you click **Calculate**, then becomes `120,000`. Reloading the tab restores the initial state. Stop the app with Ctrl+C.

## Decide what to share between views

- Supply `initial_context` for the default assumptions. `create_app()` does not call `calculate` to create the first result. Each successful execution replaces the approved context; include every field that providers need, not just changed keys.
- A dashboard accepts one `Calculation` in `create_app()`. Use `page_id` to put the form on one page, or omit it for a global form. Set `position="after"` to place it below the evidence.
- Return a finite JSON dictionary with string keys, up to 1,000,000 bytes when serialized. Use plain Python numbers, strings, booleans, lists, dictionaries and `None`. Send only results that the user may see; the signature checks integrity and does not encrypt the result or hide assumptions.
- A calculation exception leaves the last approved context in place. If an individual provider fails after approval, that view keeps its last successful evidence when available and warns that it may be stale. Views update independently; don't treat approval as an atomic refresh across pages. For inspection, the rendered view carries `data-result-revision`.

Test your numerical function directly with ordinary Python inputs. Then test that editing a display choice does not invoke it, clicking Calculate does, and a failure does not replace the previous approved result. Keep any shared inputs read-only; the toolkit does not isolate mutable state in your functions.
