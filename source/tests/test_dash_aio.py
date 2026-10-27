"""Real Dash layout and HTTP callback regressions for reusable analytical views."""

from types import SimpleNamespace

import pytest
from dash import Dash, dcc, html
from dash._utils import stringify_id


def components(node):
    if hasattr(node, "to_plotly_json"):
        yield node
        children = getattr(node, "children", None)
        for child in children if isinstance(children, (list, tuple)) else [children]:
            yield from components(child)


def test_view_layout_encapsulates_labelled_controls_loading_and_safe_error():
    from dash_dashboard.aio import ViewAIO

    block = SimpleNamespace(
        id="incurred",
        title="Incurred tracker",
        controls=(
            SimpleNamespace(
                key="uwy", label="UWY", options=("2025", "2026"), default="2026"
            ),
        ),
    )
    view = ViewAIO(block)
    nodes = list(components(view))
    assert set(view.className.split()) >= {"da-card", "da-view"}
    assert view.id == {
        "component": "AnalyticalView",
        "aio_id": "incurred",
        "part": "root",
    }
    selector = next(n for n in nodes if isinstance(n, dcc.Dropdown))
    assert selector.id == ViewAIO.ids.control("incurred", "uwy")
    assert selector.value == "2026"
    assert selector.clearable is False
    assert [option["value"] for option in selector.options] == ["2025", "2026"]
    assert [option["label"].children[-1] for option in selector.options] == [
        "2025",
        "2026",
    ]
    assert selector.options[0]["label"].children[0].children == "UWY: "
    assert any(
        isinstance(n, html.Label) and n.htmlFor == stringify_id(selector.id)
        for n in nodes
    )
    assert any(isinstance(n, dcc.Loading) for n in nodes)
    error = next(
        n for n in nodes if getattr(n, "id", None) == ViewAIO.ids.error("incurred")
    )
    assert error.role == "alert"
    assert not error.children
    assert any(getattr(n, "id", None) == ViewAIO.ids.body("incurred") for n in nodes)
    assert not any(isinstance(n, dcc.Store) for n in nodes)
    assert ViewAIO.ids.row("incurred", "2025") == {
        "component": "AnalyticalView",
        "aio_id": "incurred",
        "part": "row",
        "uwy": "2025",
    }


def make_app(provider, view_id="incurred", controls=None):
    from dash_dashboard.aio import ViewAIO, register_view_callbacks
    from dash_dashboard.model import Choice, View

    block = View(
        view_id,
        "Tracker",
        provider,
        controls=controls
        if controls is not None
        else (
            Choice("uwy", "UWY", ("2025", "2026"), "2026"),
            Choice("basis", "Basis", ("Relative", "Absolute"), "Relative"),
        ),
    )
    app = Dash(__name__)
    app.layout = html.Div(
        [dcc.Store(id="dashboard-context", data={"factor": 2}), ViewAIO(block)]
    )
    register_view_callbacks(app, [block])
    return app, block


def post_render(
    app,
    block,
    values=("2026", "Relative"),
    keys=("uwy", "basis"),
    context=None,
    root=None,
):
    from dash_dashboard.aio import ViewAIO

    callback_id = next(k for k in app.callback_map if "body" in k)
    callback = app.callback_map[callback_id]
    assert len(callback["inputs"]) == 2
    inputs = []
    for dependency in callback["inputs"]:
        value = context if dependency["id"] == "dashboard-context" else list(values)
        inputs.append({**dependency, "value": value})
    state = []
    for dependency in callback["state"]:
        value = (
            [ViewAIO.ids.control(block.id, key) for key in keys]
            if '"control"' in dependency["id"]
            else root or ViewAIO.ids.root(block.id)
        )
        state.append({**dependency, "value": value})
    return app.server.test_client().post(
        "/_dash-update-component",
        json={
            "output": callback_id,
            "outputs": [
                {"id": ViewAIO.ids.body(block.id), "property": "children"},
                {"id": ViewAIO.ids.error(block.id), "property": "children"},
            ],
            "inputs": inputs,
            "state": state,
            "changedPropIds": [
                stringify_id(ViewAIO.ids.control(block.id, keys[0])) + ".value"
            ]
            if keys
            else ["dashboard-context.data"],
        },
    )


def test_registered_callback_dispatches_validated_controls_in_canonical_order():
    from dash_dashboard.aio import ViewAIO
    from dash_dashboard.model import ViewResult
    from dashboard.blocks import TextBlock

    calls = []

    def provider(choices, context):
        calls.append((choices.copy(), context.copy()))
        return ViewResult(
            blocks=(
                TextBlock(
                    "Result",
                    (f"{choices['uwy']} {choices['basis']} {context['factor']}",),
                ),
            )
        )

    app, block = make_app(provider)
    response = post_render(
        app,
        block,
        values=("Absolute", "2025"),
        keys=("basis", "uwy"),
        context={"factor": 3},
    )
    assert response.status_code == 200, response.text
    payload = response.get_json()["response"]
    assert calls == [({"uwy": "2025", "basis": "Absolute"}, {"factor": 3})]
    assert "2025 Absolute 3" in response.text
    assert list(calls[0][0]) == ["uwy", "basis"]
    assert payload[stringify_id(ViewAIO.ids.error(block.id))]["children"] == ""


def test_duplicate_view_ids_rejected_before_callbacks_registered():
    from dash_dashboard.aio import register_view_callbacks
    from dash_dashboard.model import View, ViewResult

    first = View("same", "First", lambda choices, context: ViewResult())
    second = View("same", "Second", lambda choices, context: ViewResult())
    app = Dash(__name__)
    with pytest.raises(ValueError, match="duplicate.*same"):
        register_view_callbacks(app, [first, second])
    assert not app.callback_map


@pytest.mark.parametrize(
    "values,keys,root",
    [
        (("2026", "Relative"), ("uwy", "uwy"), None),
        (("2026", "Relative", "2025"), ("uwy", "basis", "uwy"), None),
        (
            ("2026", "Relative"),
            ("uwy", "basis"),
            {"component": "Wrong", "aio_id": "incurred", "part": "root"},
        ),
        (("2026",), ("uwy",), None),
        (("2099", "Relative"), ("uwy", "basis"), None),
        (("2026", "Relative"), ("uwy", "extra"), None),
        (
            ("2026", "Relative"),
            ("uwy", "basis"),
            {"component": "AnalyticalView", "aio_id": "unknown", "part": "root"},
        ),
    ],
)
def test_invalid_control_payload_never_dispatches_or_overwrites_body(
    values, keys, root, caplog
):
    calls = []
    app, block = make_app(lambda choices, context: calls.append(choices))
    response = post_render(app, block, values=values, keys=keys, root=root)
    assert response.status_code == 200, response.text
    from dash_dashboard.aio import ViewAIO

    payload = response.get_json()["response"]
    assert stringify_id(ViewAIO.ids.body(block.id)) not in payload
    assert (
        payload[stringify_id(ViewAIO.ids.error(block.id))]["children"]
        == "Unable to update this view. Please try again."
    )
    assert not calls
    assert any(record.exc_info for record in caplog.records)


def test_app_context_loader_is_used_before_provider_with_deep_copy(caplog):
    source = {"nested": {"factor": 2}}
    loaded = []
    observed = []

    def loader(store_data):
        loaded.append(store_data)
        return source

    def provider(choices, context):
        observed.append(context["nested"]["factor"])
        context["nested"]["factor"] = 999
        raise RuntimeError("PRIVATE provider failure")

    app, block = make_app(provider)
    app._da_context_loader = loader
    response = post_render(app, block, context={"signed": "token"})
    assert response.status_code == 200
    assert loaded == [{"signed": "token"}]
    assert observed == [2]
    assert source == {"nested": {"factor": 2}}
    assert "PRIVATE" not in response.text
    assert "PRIVATE provider failure" in caplog.text


def post_navigation(
    app,
    block,
    *,
    clicked="2025",
    counts=(1, 0),
    years=("2025", "2026"),
    current="2026",
    triggered=True,
    target=None,
):
    from dash_dashboard.aio import ViewAIO

    callback_id = next(k for k in app.callback_map if '"key":"uwy"' in k)
    callback = app.callback_map[callback_id]
    state = []
    for dependency in callback["state"]:
        if '"row"' in dependency["id"]:
            value = [ViewAIO.ids.row(block.id, year) for year in years]
        elif '"root"' in dependency["id"]:
            value = ViewAIO.ids.root(block.id)
        else:
            value = current
        state.append({**dependency, "value": value})
    return app.server.test_client().post(
        "/_dash-update-component",
        json={
            "output": callback_id,
            "outputs": {
                "id": ViewAIO.ids.control((target or block).id, "uwy"),
                "property": "value",
            },
            "inputs": [{**callback["inputs"][0], "value": list(counts)}],
            "state": state,
            "changedPropIds": [
                stringify_id(ViewAIO.ids.row(block.id, clicked)) + ".n_clicks"
            ]
            if triggered
            else [],
        },
    )


def test_navigator_sets_uwy_from_actual_trigger_not_dom_order():
    from dash_dashboard.aio import ViewAIO

    app, block = make_app(lambda choices, context: None)
    response = post_navigation(app, block, counts=(0, 1), years=("2026", "2025"))
    assert response.status_code == 200, response.text
    assert (
        response.get_json()["response"][
            stringify_id(ViewAIO.ids.control(block.id, "uwy"))
        ]["value"]
        == "2025"
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"triggered": False},
        {"counts": (0, 0)},
        {"clicked": "2099", "years": ("2099", "2026")},
        {"clicked": "2099"},
        {"current": "2025"},
        {"years": ("2025", "2025")},
        {"counts": (True, 0)},
    ],
)
def test_navigator_ignores_initial_selected_and_forged_rows(kwargs):
    app, block = make_app(lambda choices, context: None)
    response = post_navigation(app, block, **kwargs)
    assert response.status_code == 200, response.text
    assert response.get_json()["response"] == {}


def test_root_cannot_dispatch_another_registered_no_control_view():
    from dash_dashboard.aio import ViewAIO, register_view_callbacks
    from dash_dashboard.model import View, ViewResult

    calls = []
    first = View(
        "first", "First", lambda choices, context: calls.append("first") or ViewResult()
    )
    second = View(
        "second",
        "Second",
        lambda choices, context: calls.append("second") or ViewResult(),
    )
    app = Dash(__name__)
    app.layout = html.Div(
        [dcc.Store(id="dashboard-context"), ViewAIO(first), ViewAIO(second)]
    )
    register_view_callbacks(app, [first, second])
    response = post_render(
        app, first, values=(), keys=(), root=ViewAIO.ids.root(second.id)
    )
    assert response.status_code == 200
    assert not calls
    assert (
        stringify_id(ViewAIO.ids.body(first.id)) not in response.get_json()["response"]
    )


def test_navigator_cannot_target_another_registered_view():
    from dataclasses import replace

    from dash_dashboard.aio import ViewAIO, register_view_callbacks

    _, first = make_app(lambda choices, context: None, view_id="first")
    second = replace(first, id="second")
    app = Dash(__name__)
    app.layout = html.Div(
        [dcc.Store(id="dashboard-context"), ViewAIO(first), ViewAIO(second)]
    )
    register_view_callbacks(app, [first, second])
    response = post_navigation(app, second, target=first)
    assert response.status_code == 200
    assert response.get_json()["response"] == {}


def test_empty_all_controls_dispatch_initial_result_from_context():
    from dash_dashboard.model import ViewResult
    from dashboard.blocks import TextBlock

    calls = []

    def provider(choices, context):
        calls.append((choices, context))
        return ViewResult(blocks=(TextBlock("Initial", (str(context["factor"]),)),))

    app, block = make_app(provider, controls=())
    response = post_render(app, block, values=(), keys=(), context={"factor": 7})
    assert response.status_code == 200
    assert calls == [({}, {"factor": 7})]
    assert '"Initial"' in response.text


def test_apps_with_identical_view_ids_keep_independent_providers_and_contexts():
    from dash_dashboard.model import ViewResult
    from dashboard.blocks import TextBlock

    def provider(name):
        return lambda choices, context: ViewResult(
            blocks=(TextBlock(name, (str(context["factor"]),)),)
        )

    first, first_block = make_app(provider("FIRST"))
    second, second_block = make_app(provider("SECOND"))
    for app, block, factor, expected, forbidden in [
        (first, first_block, 11, "FIRST", "SECOND"),
        (second, second_block, 22, "SECOND", "FIRST"),
        (first, first_block, 33, "FIRST", "SECOND"),
    ]:
        response = post_render(app, block, context={"factor": factor})
        assert response.status_code == 200
        assert expected in response.text and forbidden not in response.text
        assert str(factor) in response.text


def test_provider_failure_preserves_last_body_then_recovers(caplog):
    from dash_dashboard.aio import ViewAIO
    from dash_dashboard.model import ViewResult
    from dashboard.blocks import TextBlock

    def provider(choices, context):
        if context["factor"] == 0:
            raise RuntimeError("PRIVATE exception details")
        return ViewResult(blocks=(TextBlock("Result", (str(context["factor"]),)),))

    app, block = make_app(provider)
    body_id = stringify_id(ViewAIO.ids.body(block.id))
    error_id = stringify_id(ViewAIO.ids.error(block.id))
    first = post_render(app, block, context={"factor": 1}).get_json()["response"]
    assert body_id in first and first[error_id]["children"] == ""
    failed = post_render(app, block, context={"factor": 0})
    assert body_id not in failed.get_json()["response"]
    assert failed.get_json()["response"][error_id]["children"]
    assert "PRIVATE" not in failed.text
    recovered = post_render(app, block, context={"factor": 2}).get_json()["response"]
    assert body_id in recovered and recovered[error_id]["children"] == ""
    assert "PRIVATE exception details" in caplog.text


@pytest.mark.parametrize("context", [[], "invalid", {"bad": float("inf")}])
def test_invalid_context_cannot_reach_provider(context):
    calls = []
    app, block = make_app(lambda choices, approved: calls.append(approved))
    response = post_render(app, block, context=context)
    assert response.status_code == 200
    assert not calls


def test_context_loader_rejection_is_safe_and_cannot_reach_provider():
    calls = []
    app, block = make_app(lambda choices, approved: calls.append(approved))

    def loader(data):
        raise ValueError("PRIVATE invalid signature")

    app._da_context_loader = loader
    response = post_render(app, block, context={"signed": "forged"})
    assert response.status_code == 200
    assert not calls
    assert "PRIVATE" not in response.text


def test_browser_initial_empty_controls_navigation_atomic_errors_and_sessions():
    """Temporary loopback server is always stopped; no persistent service."""
    import os
    from dataclasses import replace
    from threading import Thread

    import plotly.graph_objects as go
    from dash_dashboard.aio import ViewAIO, register_view_callbacks
    from dash_dashboard.model import View, ViewResult
    from dashboard.blocks import PlotlyFigure, TextBlock, TrackerRow
    from werkzeug.serving import make_server

    browser_api = pytest.importorskip("playwright.sync_api")

    def provider(choices, context):
        if choices["basis"] == "Absolute":
            raise RuntimeError("PRIVATE browser provider failure")
        return ViewResult(
            blocks=(
                TextBlock("Selection", ("Selected " + choices["uwy"],)),
                PlotlyFigure(
                    "chart",
                    "Chart",
                    go.Figure(
                        [
                            go.Scatter(x=[1, 2], y=[1, 2], name="2025"),
                            go.Scatter(x=[1, 2], y=[2, 4], name="2026"),
                        ]
                    ),
                ),
            ),
            rows=(
                TrackerRow("2025", 0.5, 100, [1, 2]),
                TrackerRow("2026", 0.6, 200, [2, 4]),
            ),
            trace_indices={"2025": 0, "2026": 1},
        )

    app, first = make_app(provider, view_id="first")
    second = replace(first, id="second")
    empty = View(
        "empty",
        "No controls",
        lambda choices, context: ViewResult(
            blocks=(TextBlock("Context-only initial result", ("Ready",)),)
        ),
    )
    # Build a fresh app so each callback set is registered once.
    app = Dash(__name__)
    app.layout = html.Div(
        [
            dcc.Store(id="dashboard-context", data={}),
            ViewAIO(first),
            ViewAIO(second),
            ViewAIO(empty),
        ]
    )
    register_view_callbacks(app, [first, second, empty])
    server = make_server("127.0.0.1", 0, app.server, threaded=True)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with browser_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                session = browser.new_context(viewport={"width": 1280, "height": 1100})
                page = session.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}")
                browser_api.expect(
                    page.get_by_text("Context-only initial result", exact=True)
                ).to_be_visible()
                one = page.locator(".da-view").nth(0)
                two = page.locator(".da-view").nth(1)
                browser_api.expect(one.locator('[data-uwy="2026"]')).to_have_attribute(
                    "aria-pressed", "true"
                )
                browser_api.expect(two.locator('[data-uwy="2026"]')).to_have_attribute(
                    "aria-pressed", "true"
                )
                one.locator('[data-uwy="2025"]').click()
                browser_api.expect(
                    one.get_by_text("Selected 2025", exact=True)
                ).to_be_visible()
                browser_api.expect(one.locator('[data-uwy="2025"]')).to_have_attribute(
                    "aria-pressed", "true"
                )
                browser_api.expect(two.locator('[data-uwy="2026"]')).to_have_attribute(
                    "aria-pressed", "true"
                )
                page.wait_for_function(
                    "document.querySelector('.da-view .js-plotly-plot')?.data?.length === 2"
                )
                assert one.locator(".js-plotly-plot").evaluate(
                    "el => el.data[0].line.width > el.data[1].line.width"
                )
                assert (
                    one.get_by_label("Basis").evaluate("el => el.tagName") == "BUTTON"
                )
                one.get_by_label("Basis").press("Enter")
                browser_api.expect(page.get_by_role("listbox")).to_be_visible()
                page.get_by_role("option", name="Basis: Absolute", exact=True).click()
                browser_api.expect(one.get_by_role("alert")).to_have_text(
                    "Unable to update this view. Please try again."
                )
                browser_api.expect(
                    one.get_by_text("Selected 2025", exact=True)
                ).to_be_visible()
                assert "PRIVATE" not in one.inner_text()
                another = browser.new_context()
                other_page = another.new_page()
                other_page.goto(f"http://127.0.0.1:{server.server_port}")
                browser_api.expect(
                    other_page.locator(".da-view").nth(0).locator('[data-uwy="2026"]')
                ).to_have_attribute("aria-pressed", "true")
                assert not errors
                evidence = os.environ.get("DASH_AIO_SCREENSHOT")
                if evidence:
                    page.screenshot(path=evidence, full_page=True)
                another.close()
                session.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
        assert not worker.is_alive()
