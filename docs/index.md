# Reserving Studio Dashboard

Reserving Studio Dashboard is a Python toolkit for building actuarial review apps in Dash. Use it to display loss and premium triangles, compare development by underwriting year, and review the outputs of your own reserving calculations. You supply the observations, methods and assumptions. The toolkit renders the evidence and wires up the controls.

![The synthetic reference app, with its page navigation, incurred tracker and underwriting-year navigator](images/dashboard-workspace.png)

These pages describe the `0.3.0` API. They assume basic Python and familiarity with the data you want to show. You do not need to write Dash callbacks to use the standard blocks.

| If you want to… | Start here |
| --- | --- |
| Install the package and run a small dashboard | [Quickstart](quickstart.md) |
| Choose components for another project without reading the toolkit source | [Integration guide](integration.md) |
| See what a finished dashboard can look like | [Reference app and gallery](examples.md) |
| Turn your data into tables, trackers, charts and cards | [Build a review page](build-a-review-page.md) |
| Apply assumptions only when the analyst clicks Calculate | [Connect a calculation](connect-a-calculation.md) |
| Refit after link-ratio exclusions or tail and BF edits | [Build an editable link-ratio workflow](edit-link-ratios.md) |
| Understand missing values, units, browser state and runtime limits | [Data and runtime](data-and-runtime.md) |
| Look up a constructor, field or default | [Python API reference](api.md) |

The toolkit does not ship a reserving engine, authenticate users, or persist work across reloads. The packaged reference app uses synthetic data. For changes by version, see the [GitHub releases](https://github.com/Hendrik240298/reserving-studio-dashboard/releases).
