# Data and runtime

## Keep calculation and presentation separate

Your application prepares a valuation snapshot. It decides which observations are available, what the accepted estimates are, and what each ratio or comparison means. The toolkit validates and presents the evidence it receives. Neither the chart nor the table infers an ultimate, aggregates a segment, fills gaps, or turns a reference spread into a confidence interval.

| Meaning | What to provide |
| --- | --- |
| Observed zero or flat development | A numeric zero or the actual repeated value. |
| Not observed as of valuation | `None`. Future triangle cells are blank; tracker lines do not connect through gaps. |
| Observed but a derived value is undefined | `None`. In a triangle, declare the position in `unavailable_cells` if it is inside the observed region. |
| Amounts | Keep source amounts in their declared unit. If a triangle displays thousands, use `amount_scale=1_000` and label that unit. If your source already uses thousands, do not scale it again. |
| Percentages | Pass fractions (for example `0.125` for `12.5%`). State the denominator; current written premium, ultimate written premium and ultimate earned premium are not interchangeable. |
| Incremental versus cumulative | Prepare the two series explicitly on one observation calendar. Do not treat unknown future cumulative cells as zero when differencing. |

A figure, chart band, record table and metric placed together should agree on valuation date, units and analytical basis. A band has only the meaning specified by the provider. Label the construction rather than naming it after an uncertainty measure it does not estimate.

## Pick the right state boundary

| Action | What changes |
| --- | --- |
| Change a `Choice` or select a tracker year | A view prepares a display result from the current inputs; the explicit model calculation does not run. |
| Open an input table from a read-only triangle cell | The server sends only that cell's prepared detail. In a `View`, it calls the display provider again against the rendered choices and approved context; it does not rerun the model. |
| Sort or filter a record grid | Only that grid's display changes in the browser. |
| Edit `NumberInput` values, then click Calculate | Edits alone do not compute. A successful calculate call replaces the browser's approved context and views refresh independently. |
| Change an exclusion, fit choice, tail setting or a priori value in a controlled editor | The editor submits a complete draft and requests its own fit. Only a response for the current edit can replace the fitted evidence. |
| Switch basis or CL/BF method in linked Results | The editor uses previously computed values without fitting. |

Keep providers safe to call again. Treat app definitions and captured data as read-only: the dataclasses are shallowly frozen. Tab-local calculation and editor state does not protect shared mutable globals or persistent stores that your own functions write to. Reloading returns the app to its initial state; restarting the app process invalidates older signed contexts.

## Know what reaches the browser

Assume anything you display, and any approved calculation context, is readable by the browser user. A hidden page is not an access boundary. The layout constructs every page, so static tables on hidden pages are included in the initial response. A Community grid's client-side filter does not reduce the data already sent. Select and aggregate upstream, send only necessary columns and rows, and measure on a representative dataset before shipping a large review app.

Do not send credentials, connection settings, complete model objects or unrelated records in layouts, chart traces, tables or contexts. The approved context is signed for integrity, not encrypted. The local demo runs on loopback. The toolkit does not provide production authentication, authorization, durable audit storage, a job queue or shared multi-worker session state. Treat hosting and data access as application concerns; the intended runtime here is a single process with synchronous calculations.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Import or console command not found | Run `python -m pip show reserving-studio-dashboard` in the same environment that launches the app. Retry with `python -m reserving_studio_dashboard.examples.reference`. |
| Port 8050 is in use | Stop the other local app or use `--port 8051` for the reference app (or edit `app.run(port=...)` in your script). Open the matching loopback address. |
| A triangle rejects row or age order | Sort unique UWYs and increasing positive age keys before construction. Declare undefined ratios inside the observed region instead of treating them as future cells. |
| A percentage is 100 times too large, or numeric filtering does not match | Pass fractions as numbers. Record filters match underlying values, not the formatted text. |
| A view or fit keeps showing an older result | Read the inline error and the server log. Check provider return types, evidence shape and IDs. A failed view or fit can retain its last good evidence. |
| Calculation state becomes invalid after restarting the server | Reload the tab to get a new signed context. Do not treat the tab as session storage you can recover. |

For examples of the data conventions in practice, see the [synthetic reference app](examples.md#read-the-demo-on-its-own-terms).
