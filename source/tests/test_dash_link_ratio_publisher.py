"""Public publisher state for controlled link-ratio sessions."""

import json

import pytest

from reserving_studio_dashboard import (
    Dashboard,
    DataTable,
    LinkRatioControls,
    LinkRatioFit,
    LinkRatioTriangle,
    Page,
    PlotlyFigure,
    TableColumn,
    create_app,
    triangle,
)


def _editor(fit=None, **controls):
    surface = triangle(DataTable("ratios", "Observed link ratios", (
        TableColumn("uwy", "UWY"),
        TableColumn("3", "3–6", "number"),
        TableColumn("6", "6–9", "number"),
    ), (
        {"uwy": "2020", "3": 1.2, "6": 1.05},
        {"uwy": "2021", "3": 1.1, "6": None},
    )), number_decimals=3, unavailable_cells=(("2021", "6"),))

    def table(key, label, value_format):
        return DataTable(key, "Results", (
            TableColumn("uwy", "UWY"),
            TableColumn("method", "Method"),
            TableColumn("reserve", label, value_format),
        ), (
            {"uwy": "2020", "method": "CL", "reserve": 10},
            {"uwy": "2021", "method": "CL", "reserve": 20},
        ))

    def baseline(value=1.0):
        return LinkRatioFit(
            {"LDF": (1.2 + value, 1.05), "Tail": (1.1, None)},
            1.05,
            PlotlyFigure("ratios-pattern", "Emergence", {"data": [{"y": [value, 1]}]}),
            table("ratios-output", "Reserve (EUR)", "amount"),
            projected_columns=(),
            relative_results=table("ratios-relative", "Reserve / premium", "percent"),
            method_values={"2020": {"CL": {}, "BF": {}}, "2021": {"CL": {}, "BF": {}}},
        )

    initial = baseline()
    calls = []

    def default_fit(draft):
        if ("2021", "3") in draft.drops:
            raise ValueError("Synthetic fit failure")
        calls.append(draft)
        return baseline(0.01 * len(draft.drops))

    return LinkRatioTriangle(
        surface, (("2020", "3"), ("2020", "6"), ("2021", "3")), initial, fit or default_fit,
        controls=LinkRatioControls(
            (), ("3", "6"), {"2020": 0.6, "2021": 0.65}, **controls,
        ),
        separate_emergence=True,
    ), calls


def test_initial_tail_selections_are_public_and_independent():
    editor, _ = _editor(initial_tail_fit_ages=("6", "3"), initial_attachment_age="6")
    assert editor.state_id.endswith("--state")
    app = create_app(Dashboard("Publisher", "Synthetic", (
        Page("fit", "Fit", [editor]),
        Page("results", "Results", [editor.results_block()]),
        Page("apriori", "A priori", [editor.apriori_block()]),
        Page("emergence", "Emergence", [editor.emergence_block()]),
    )))
    layout = json.loads(app.server.test_client().get("/_dash-layout").get_data(as_text=True))
    nodes = []

    def walk(node):
        if isinstance(node, dict):
            if "props" in node:
                nodes.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(layout)
    state = next(node for node in nodes if node.get("props", {}).get("id") == editor.state_id)
    data = state["props"]["data"]
    assert data == {
        "revision": 0, "draft": data["draft"], "selection": {},
        "applied": {"revision": 0, "draft": data["draft"], "evidence": {
            "Absolute": [{"uwy": "2020", "method": "CL", "reserve": 10},
                         {"uwy": "2021", "method": "CL", "reserve": 20}],
            "Relative": [{"uwy": "2020", "method": "CL", "reserve": 10},
                         {"uwy": "2021", "method": "CL", "reserve": 20}],
            "methods": {"2020": {"CL": {}, "BF": {}}, "2021": {"CL": {}, "BF": {}}},
        }},
    }
    assert data["draft"]["tail_fit_ages"] == ["6", "3"]
    assert data["draft"]["attachment_age"] == "6"
    config = json.loads(next(node for node in nodes if node.get("type") == "Div"
                                    and "data-link-ratio" in node["props"])["props"]["data-link-ratio"])
    assert config["initial"]["tail_fit_ages"] == ["6", "3"]
    assert config["initial"]["attachment_age"] == "6"
    assert config["state_id"] == editor.state_id


@pytest.mark.parametrize("controls", [
    {"initial_tail_fit_ages": ("3", "3")},
    {"initial_tail_fit_ages": ("12",)},
    {"initial_attachment_age": "12"},
    {"initial_tail_fit_ages": "3"},
])
def test_invalid_initial_tail_selections_are_rejected_before_fit(controls):
    editor, calls = _editor(**controls)
    with pytest.raises(ValueError):
        create_app(Dashboard("Publisher", "Synthetic", (
            Page("fit", "Fit", [editor]),
            Page("results", "Results", [editor.results_block()]),
            Page("apriori", "A priori", [editor.apriori_block()]),
        )))
    assert not calls


def test_public_state_tracks_applied_draft_evidence_revision_and_selection():
    expect = pytest.importorskip("playwright.sync_api").expect
    from dash import Input, Output, State, html

    from test_dash_browser import browser, navigate

    editor, calls = _editor(initial_tail_fit_ages=("3", "6"), initial_attachment_age="6")
    app = create_app(Dashboard("Publisher", "Synthetic", (
        Page("fit", "Fit", [editor]),
        Page("apriori", "A priori", [editor.apriori_block()]),
        Page("results", "Results", [editor.results_block()]),
        Page("emergence", "Emergence", [editor.emergence_block()]),
    )), page_panels={"results": html.Div([
        html.Button("Finalize & Continue", id="publisher-finalize", n_clicks=0, disabled=False),
        html.P(id="publisher-status"),
        html.Pre(id="publisher-observed"),
    ])})
    received = []

    @app.callback(Output("publisher-status", "children"), Input("publisher-finalize", "n_clicks"),
                  State(editor.state_id, "data"), prevent_initial_call=True)
    def finalize(clicks, state):
        if not state or state["revision"] != state["applied"]["revision"] or state["draft"] != state["applied"]["draft"]:
            return "refused"
        received.append(state)
        return f"finalized {state['applied']['revision']}"

    app.clientside_callback(
        """function(state) {
            return !state || state.revision !== state.applied.revision ||
                JSON.stringify(state.draft) !== JSON.stringify(state.applied.draft);
        }""",
        Output("publisher-finalize", "disabled"), Input(editor.state_id, "data"),
    )
    app.clientside_callback(
        "function(state) { return JSON.stringify(state); }",
        Output("publisher-observed", "children"), Input(editor.state_id, "data"),
    )

    with browser(app) as (page, *_):
        def state():
            return json.loads(page.locator("#publisher-observed").inner_text())
        expect(page.locator("#publisher-observed")).to_contain_text("applied")
        initial = state()
        assert initial["revision"] == initial["applied"]["revision"] == 0
        assert initial["draft"] == initial["applied"]["draft"]
        assert initial["applied"]["evidence"]["methods"]["2020"]["BF"] == {}
        fit_buttons = page.locator('[data-edit="fit"]')
        assert [fit_buttons.nth(i).get_attribute("aria-pressed") for i in range(2)] == ["true", "true"]
        expect(page.locator('[data-edit="attach"][data-age="6"]')).to_have_attribute("aria-pressed", "true")
        finalize = page.locator("#publisher-finalize")
        expect(finalize).to_be_enabled()

        import re
        endpoint = re.compile(r"/_dash-update-component(?:\\?.*)?$")
        held = []

        def hold(route):
            request = route.request
            if request.method == "POST" and endpoint.search(request.url) and request.post_data_json.get("output") == "da-link-ratio-ratios--response.data":
                held.append(route)
            else:
                route.continue_()

        page.route(endpoint, hold)
        first = page.locator('[data-edit="drop"][data-uwy="2020"][data-age="3"]')
        second = page.locator('[data-edit="drop"][data-uwy="2020"][data-age="6"]')
        first.click()
        second.click()
        expect(finalize).to_be_disabled()
        expect(page.locator("#publisher-observed")).to_contain_text('"revision":2')
        pending = state()
        assert pending["revision"] == 2 and pending["applied"]["revision"] == 0
        assert not calls
        assert len(held) == 2
        def is_fit_response(response):
            try:
                payload = response.request.post_data_json or {}
                return response.ok and payload.get("output") == "da-link-ratio-ratios--response.data"
            except Exception:
                return False

        with page.expect_response(is_fit_response):
            held[1].continue_()
        expect(finalize).to_be_enabled()
        expect(page.locator('[data-factor-row="LDF"] td').nth(0)).to_have_attribute("title", "1.22")
        applied = state()
        assert applied["revision"] == applied["applied"]["revision"] == 2
        assert applied["draft"] == applied["applied"]["draft"]
        assert applied["draft"]["drops"] == [["2020", "3"], ["2020", "6"]]
        assert applied["applied"]["evidence"]["Absolute"][0]["reserve"] == 10
        with page.expect_response(is_fit_response):
            held[0].continue_()
        page.wait_for_timeout(100)
        expect(page.locator('[data-factor-row="LDF"] td').nth(0)).to_have_attribute("title", "1.22")
        assert state()["applied"]["revision"] == 2
        assert len(calls) == 2
        page.unroute(endpoint, hold)

        failure = page.locator('[data-edit="drop"][data-uwy="2021"][data-age="3"]')
        failure.click()
        expect(page.locator("#da-link-ratio-ratios--status")).to_have_text("Fit failed — previous fit shown.")
        expect(finalize).to_be_disabled()
        failed = state()
        assert failed["revision"] == 3 and failed["applied"]["revision"] == 2
        expect(page.locator('[data-factor-row="LDF"] td').nth(0)).to_have_attribute("title", "1.22")
        failure.click()
        expect(finalize).to_be_enabled()
        recovered = state()
        assert recovered["revision"] == recovered["applied"]["revision"] == 4

        results = navigate(page, "Results")
        before = len(calls)
        method = results.locator('.ag-row[row-id="2020"] [col-id="method"]')
        method.dblclick()
        results.locator('.ag-cell-edit-wrapper .ag-select').press("Enter")
        page.get_by_role("option", name="BF", exact=True).click()
        expect(method).to_have_text("BF")
        expect(page.locator("#publisher-observed")).to_contain_text('"selection":{"2020":"BF"}')
        assert state()["selection"] == {"2020": "BF"}
        assert len(calls) == before
        expect(finalize).to_be_enabled()
        finalize.click()
        expect(page.locator("#publisher-status")).to_have_text("finalized 4")
        assert len(received) == 1
        assert received[0]["applied"]["revision"] == 4
        assert received[0]["selection"] == {"2020": "BF"}
        assert received[0]["applied"]["evidence"]["methods"]["2020"]["BF"] == {}
