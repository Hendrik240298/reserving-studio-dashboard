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


def test_view_layout_encapsulates_labelled_controls_and_safe_error():
    from reserving_studio_dashboard.aio import ViewAIO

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
    assert not any(isinstance(n, dcc.Loading) for n in nodes)
    ordinary_view = ViewAIO(SimpleNamespace(id="ordinary", title="Ordinary", controls=()))
    assert any(isinstance(n, dcc.Loading) for n in components(ordinary_view))
    error = next(
        n for n in nodes if getattr(n, "id", None) == ViewAIO.ids.error("incurred")
    )
    assert error.role == "alert"
    assert not error.children
    assert any(getattr(n, "id", None) == ViewAIO.ids.body("incurred") for n in nodes)
    assert {n.id["part"] for n in nodes if isinstance(n, dcc.Store)} == {"request", "response"}
    assert ViewAIO.ids.row("incurred", "2025") == {
        "component": "AnalyticalView",
        "aio_id": "incurred",
        "part": "row",
        "uwy": "2025",
    }


def make_app(provider, view_id="incurred", controls=None):
    from reserving_studio_dashboard.aio import ViewAIO, register_view_callbacks
    from reserving_studio_dashboard.model import Choice, View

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
    tracker_render="",
    client=None,
    request=1,
):
    from reserving_studio_dashboard.aio import ViewAIO

    callback_id = next(k for k in app.callback_map if '"part":"response"' in k)
    callback = app.callback_map[callback_id]
    state = []
    for dependency in callback["state"]:
        value = (
            context
            if dependency["id"] == "dashboard-context"
            else list(values)
            if dependency["property"] == "value"
            else [ViewAIO.ids.control(block.id, key) for key in keys]
            if '"control"' in dependency["id"]
            else tracker_render
            if dependency["property"] == "data-tracker-render"
            else root or ViewAIO.ids.root(block.id)
        )
        state.append({**dependency, "value": value})
    return (client or app.server.test_client()).post(
        "/_dash-update-component",
        json={
            "output": callback_id,
            "outputs": {"id": ViewAIO.ids.response(block.id), "property": "data"},
            "inputs": [{"id": ViewAIO.ids.request(block.id), "property": "data", "value": request}],
            "state": state,
            "changedPropIds": [stringify_id(ViewAIO.ids.request(block.id)) + ".data"],
        },
    )


def render_packet(response, view):
    from reserving_studio_dashboard.aio import ViewAIO

    payload = response.get_json()
    assert "sideUpdate" not in payload
    return payload["response"][stringify_id(ViewAIO.ids.response(view.id))]["data"]


def test_tracker_replaces_evidence_when_provider_changes_navigator_values():
    import plotly.graph_objects as go

    from reserving_studio_dashboard import PlotlyFigure, TrackerRow, ViewResult

    def provider(choices, context):
        return ViewResult(
            (PlotlyFigure("track", "Tracker", go.Figure(go.Scatter(y=[1, 2]))),),
            tuple(TrackerRow(year, None, context["amount"], ()) for year in ("2025", "2026")),
        )

    app, view = make_app(provider)
    first = render_packet(post_render(app, view, context={"amount": 100}), view)
    signature = first["signature"]
    response = post_render(
        app, view, values=("2025", "Relative"), context={"amount": 100},
        tracker_render=signature, request=2,
    )
    view_update = render_packet(response, view)
    assert view_update["request"] == 2
    assert "body" not in view_update
    assert any("figure" in props for _, props in view_update["updates"])

    response = post_render(app, view, context={"amount": 250}, tracker_render=signature)
    revised = render_packet(response, view)
    assert "updates" not in revised
    assert revised["signature"] != signature
    assert "250" in str(revised["body"])


def test_registered_callback_dispatches_validated_controls_in_canonical_order():
    from reserving_studio_dashboard.blocks import TextBlock
    from reserving_studio_dashboard.model import ViewResult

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
    payload = render_packet(response, block)
    assert calls == [({"uwy": "2025", "basis": "Absolute"}, {"factor": 3})]
    assert "2025 Absolute 3" in response.text
    assert list(calls[0][0]) == ["uwy", "basis"]
    assert payload["error"] == ""


def test_duplicate_view_ids_rejected_before_callbacks_registered():
    from reserving_studio_dashboard.aio import register_view_callbacks
    from reserving_studio_dashboard.model import View, ViewResult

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
    payload = render_packet(response, block)
    assert "body" not in payload
    assert payload["error"] == "Unable to update this view. Please try again."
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


def test_navigator_has_no_server_callback():
    app, _ = make_app(lambda choices, context: None)
    dependencies = app.server.test_client().get("/_dash-dependencies").get_json()
    navigation = next(item for item in dependencies if '"key":"uwy"' in item["output"])
    assert navigation["clientside_function"]
    assert "callback" not in app.callback_map[navigation["output"]]


def test_root_cannot_dispatch_another_registered_no_control_view():
    from reserving_studio_dashboard.aio import ViewAIO, register_view_callbacks
    from reserving_studio_dashboard.model import View, ViewResult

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
    assert "body" not in render_packet(response, first)


def test_empty_all_controls_dispatch_initial_result_from_context():
    from reserving_studio_dashboard.blocks import TextBlock
    from reserving_studio_dashboard.model import ViewResult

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
    from reserving_studio_dashboard.blocks import TextBlock
    from reserving_studio_dashboard.model import ViewResult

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
    from reserving_studio_dashboard.blocks import TextBlock
    from reserving_studio_dashboard.model import ViewResult

    def provider(choices, context):
        if context["factor"] == 0:
            raise RuntimeError("PRIVATE exception details")
        return ViewResult(blocks=(TextBlock("Result", (str(context["factor"]),)),))

    app, block = make_app(provider)
    first = render_packet(post_render(app, block, context={"factor": 1}), block)
    assert "body" in first and first["error"] == ""
    failed = post_render(app, block, context={"factor": 0})
    failure = render_packet(failed, block)
    assert "body" not in failure
    assert failure["error"]
    assert "PRIVATE" not in failed.text
    recovered = render_packet(post_render(app, block, context={"factor": 2}), block)
    assert "body" in recovered and recovered["error"] == ""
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
    from werkzeug.serving import make_server

    from reserving_studio_dashboard.aio import ViewAIO, register_view_callbacks
    from reserving_studio_dashboard.blocks import PlotlyFigure, TextBlock, TrackerRow
    from reserving_studio_dashboard.model import View, ViewResult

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
                    "Unable to update this view. Showing the last successful result, "
                    "which may not match the current selections."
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


def test_browser_view_failure_warns_only_when_showing_retained_evidence():
    from reserving_studio_dashboard import (
        Choice,
        Dashboard,
        Page,
        TextBlock,
        View,
        ViewResult,
        create_app,
    )

    expect = pytest.importorskip("playwright.sync_api").expect
    from test_dash_browser import browser

    def provider(choices, _context):
        if choices["basis"] == "Unavailable":
            raise RuntimeError("PRIVATE provider failure")
        if choices["basis"] == "Empty":
            return ViewResult()
        return ViewResult(blocks=[TextBlock("Evidence", (choices["basis"] + " result",))])

    control = Choice(
        "basis",
        "Basis",
        ("Unavailable", "Absolute", "Relative", "Empty"),
        "Unavailable",
        presentation="segmented",
    )
    view = View("amounts", "Amounts", provider, controls=[control])
    app = create_app(Dashboard("Test", "Synthetic", [Page("results", "Results", [view])]))
    with browser(app, (1280, 900)) as (page, *_):
        result = page.locator(".da-view")
        alert = result.get_by_role("alert")
        expect(alert).to_have_text("Unable to update this view. Please try again.")
        expect(result.locator(".da-view-body")).to_be_empty()

        result.get_by_text("Absolute", exact=True).click()
        retained = result.get_by_text("Absolute result", exact=True)
        expect(retained).to_be_visible()
        expect(alert).to_be_empty()

        result.get_by_text("Unavailable", exact=True).click()
        expect(alert).to_have_text(
            "Unable to update this view. Showing the last successful result, "
            "which may not match the current selections."
        )
        expect(retained).to_be_visible()

        result.get_by_text("Relative", exact=True).click()
        current = result.get_by_text("Relative result", exact=True)
        expect(current).to_be_visible()
        expect(retained).to_have_count(0)
        expect(alert).to_be_empty()

        result.get_by_text("Empty", exact=True).click()
        expect(current).to_have_count(0)
        expect(alert).to_be_empty()

        result.get_by_text("Unavailable", exact=True).click()
        expect(alert).to_have_text("Unable to update this view. Please try again.")
