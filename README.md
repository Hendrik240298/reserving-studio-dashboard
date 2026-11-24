# reserving-studio · analytical dashboard toolkit

A composition-first Python toolkit for analytical dashboards. Assemble pages from metrics, charts, tables, triangles and interactive development trackers. Ordinary Python functions supply calculations and prepared evidence; the toolkit owns routine frontend wiring.

## Run

Requires Python 3.12 or newer. Run setup on the machine where you will launch the dashboard, using the same interpreter for installation and execution. From this directory:

```sh
python3 -m venv .venv-local
.venv-local/bin/python -m pip install --upgrade -e .
.venv-local/bin/python -m dash_examples.reference --port 8050
```

Open http://127.0.0.1:8050. Keep the process running; Ctrl+C stops it. Importing a module does not start a server.

Editable installation uses the current source files; restart the application and reload the browser after changes. Rerun the install command when dependencies change. Container and host installations are separate even when they share the source directory; a successful container installation does not install the package for the host interpreter. Keep their virtual environments separate.

The reference navigation is Details, Triangle Data, Triangle Analysis, Emergence Patterns, Reserving Results, Actual vs Expected, Incurred Tracker, Premium Tracker and Components. Results shows the filterable results grid; portfolio totals appear on Details. Components shows reusable blocks and houses the explicit ultimate-selection example. The bundled data is deterministic and synthetic: the example applies an ultimate multiplier, actual-versus-expected uses the previous observed quarterly increment as its expectation, and relative tracker bands are fixed reference spreads rather than fitted probability coverage. See the data policy before substituting a numerical backend.

## Read next

- [Authoring](DASH_AUTHORING.md): functions, controls, standard components and custom figures.
- [Workspace design](DESIGN.md): navigation, controls, analytical density and responsive behaviour.
- [Architecture](ARCHITECTURE.md): responsibilities and state boundaries.
- [Data contract](DATA_CONTRACT.md): calendar, measures, units and missingness.
- [Data policy](DATA_POLICY.md): example and validation inputs.
- [Principles](DASHBOARD_MANIFESTO.md): product and engineering standards.
- [Roadmap](DASHBOARD_TASKS.md): current capabilities and open work.

## Development

```sh
python3 -m venv .venv-dev
.venv-dev/bin/python -m pip install -e '.[test]'
.venv-dev/bin/python -m playwright install chromium
PYTHONPATH=source .venv-dev/bin/python -m pytest -q
```

Dash is the primary live application runtime. The repository also contains generic static and Panel presentation components. Generated outputs and test evidence belong under ignored `build/`.
