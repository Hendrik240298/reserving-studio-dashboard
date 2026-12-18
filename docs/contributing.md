# Develop the toolkit

Use this guide if you are changing `reserving-studio-dashboard` itself. If you are building an app that uses the package, start with the [integration guide](integration.md) instead.

## Set up the checkout

Use Python 3.12 or newer in an activated virtual environment. From the repository root, run:

```sh
python -m pip install -e '.[test]'
python -m playwright install chromium
```

The editable install lets you exercise changes in the checkout. Use the same `python` for install, lint and tests. If the browser cache is not writable, set `PLAYWRIGHT_BROWSERS_PATH` to a writable directory for both installation and test runs. If Playwright reports missing system libraries, install the required Chromium dependencies for your platform; CI uses `python -m playwright install --with-deps chromium` on its Ubuntu runner.

To inspect the running app with synthetic data:

```sh
python -m reserving_studio_dashboard.examples.reference --port 8050
```

Open [127.0.0.1:8050](http://127.0.0.1:8050). The [reference app tour](examples.md) describes the pages and how to exercise them.

## Find the right layer

The package lives in `source/reserving_studio_dashboard/`. Start with [the architecture notes](https://github.com/Hendrik240298/reserving-studio-dashboard/blob/main/ARCHITECTURE.md) and follow only the relevant paths. The repository's [`AGENTS.md`](https://github.com/Hendrik240298/reserving-studio-dashboard/blob/main/AGENTS.md) records the working rules for this checkout.

Use the [design principles](vision.md) to judge proposed changes to the authoring API: does the change make the application code easier to read without shifting routine frontend work onto every dashboard author?

| If the change is about… | Start with |
| --- | --- |
| Public imports, constructor inputs or validation | `__init__.py`, `model.py`, `blocks.py`, `analytical.py` |
| The shell, navigation or explicit Calculate action | `app.py` |
| Display controls, provider refresh or tracker selection | `aio.py`, `analytical.py` |
| How charts, tables or layouts render | `rendering.py`, `assets/styles.css`, and the relevant JS asset if interaction is involved |
| Link-ratio fitting controls and linked results | `link_ratio.py`, `link_ratio_controls.py`, `assets/link_ratio.js` |
| The demo or its data | `examples/reference.py`, `examples/reference_data.py`, `examples/calendar_data.py` |

Keep numerical models out of the toolkit. Use neutral synthetic inputs when adding demos or regressions, and keep missing values, zeros, units and denominators explicit. A behavior change affecting a public constructor or provider should update the [API reference](api.md) and the affected example or task guide.

## Test the change

Add a focused regression under `source/tests/`. Test validation and preparation in Python; use the existing Chromium tests for interactions, screen layout, and callback lifecycle. For a documentation example, prefer a test that executes the actual Markdown block, not a second copy of it. To check the documented apps and layout:

```sh
python -m pytest -q source/tests/test_dash_public_package.py source/tests/test_dash_docs_examples.py
```

Run the full local checks before handing off changes:

```sh
python -m ruff check .
python -m pytest -q
```

The optional public-fixture test is skipped unless `CALENDAR_PUBLIC_SAMPLE` is set. Keep generated evidence under ignored `build/` and keep local-only notes out of any docs site you build.

## Check the package when changing distribution files

```sh
python -m pip install build twine
python -m build --outdir build/wheels
python -m twine check --strict build/wheels/*
```

The default build creates a source archive and builds the wheel from it. [GitHub CI](https://github.com/Hendrik240298/reserving-studio-dashboard/blob/main/.github/workflows/ci.yml) tests the installed wheel against the files in the source archive, not an editable checkout. If you add a documentation page or screenshot, verify it is included by `MANIFEST.in` and present in the archive. A branch push runs CI; it does not publish a release. Release tagging is a separate, authorized action.
