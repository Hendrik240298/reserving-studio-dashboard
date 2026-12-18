# Vision and design principles

A dashboard definition should read like the page it creates: put a tracker next to a summary, then put the records below. A colleague should be able to move a block or add a new page without tracing callbacks or changing CSS. The shared frontend belongs in the toolkit so the application code can describe the analysis and the layout.

This is the alternative to the roughly 5,000-line dashboard frontend that started the project. The goal is to make polished dashboards easy to build and to keep the Python easy to read after the dashboard grows.

## Principles

- **Compose with recognizable parts.** Build with pages, rows, and analytical blocks. Prefer standard trackers, triangles, tables and metrics. Use a custom figure when the evidence needs a different chart, or a native Dash panel when the workflow needs a control the toolkit does not provide.
- **Keep analytical decisions in the application.** Accept ordinary Python functions through explicit bindings. Keep the model, preparation and presentation separate. Preserve missing versus zero, and make the units, denominators, references and result revisions visible where they matter.
- **Make interaction predictable.** A display choice selects which evidence to show. A successful calculation or fit updates the result. Every enabled control should have an observable effect. The toolkit handles routine layout, formatting, callbacks and chart resizing.
- **Make the defaults worth keeping.** Use restrained styling and keep numerical detail readable. Test the actual layout, legends, keyboard focus and interactions on wide and narrow screens. Use deterministic synthetic examples and identify any public validation fixtures separately.

## Where to stop

Reserving Studio Dashboard is a toolkit for live Dash applications, not a general application framework or a reserving engine. Prefer a reusable block over a page-specific workaround, but wait for a repeated need before adding an abstraction. New themes, navigation shells, background jobs, persistent state and standalone exports deserve a concrete use case and their own acceptance criteria.

## Read next

- [Runnable layout example](build-a-review-page.md#compose-pages-with-rows-and-columns): what the authoring model looks like in Python.
- [Workspace design](https://github.com/Hendrik240298/reserving-studio-dashboard/blob/main/DESIGN.md): how the visual and interaction defaults work in practice.
- [Architecture](https://github.com/Hendrik240298/reserving-studio-dashboard/blob/main/ARCHITECTURE.md) and [Data and runtime](data-and-runtime.md): where responsibilities and state live, and what the current toolkit does not provide.
