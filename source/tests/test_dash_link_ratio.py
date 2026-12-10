from dataclasses import replace

import pytest

from reserving_studio_dashboard import (
    Dashboard,
    DataTable,
    Grid,
    LinkRatioControls,
    LinkRatioFit,
    LinkRatioTriangle,
    Page,
    PlotlyFigure,
    TableColumn,
    create_app,
    triangle,
)


@pytest.fixture
def editor_factory():
    def make(fit=None, *, allowed=(("2020", "3"),), drops=(), key="ratios"):
        surface = triangle(
            DataTable(key, "Link ratios", (
                TableColumn("uwy", "UWY"), TableColumn("3", "3–6", "number"),
                TableColumn("6", "6–9", "number"),
            ), ({"uwy": "2020", "3": 1.23, "6": None}, {"uwy": "2021", "3": 1.12})),
            unavailable_cells=(("2020", "6"),),
        )
        initial = LinkRatioFit(
            {"LDF": (1.23, 1.01), "Tail": (1.23, None)}, 1.01,
            PlotlyFigure(f"{key}-pattern", "Emergence", {"data": [{"y": [0.5, 1]}]}),
            DataTable(f"{key}-output", "Results", (TableColumn("uwy", "UWY"),), ({"uwy": "2020"},)),
        )
        return LinkRatioTriangle(surface, allowed, initial, fit or (lambda _: initial), initial_drops=drops)

    return make


def _app(editor, emergence=()):
    return create_app(Dashboard("Test", "Sample", (
        Page("fit", "Fit", [Grid([editor], [100])]),
        Page("results", "Results", [editor.results_block()]),
        *emergence,
    )))


def _request(app, revision, drops):
    output = "da-link-ratio-ratios--response.data"
    return app.server.test_client().post("/_dash-update-component", json={
        "output": output, "outputs": {"id": output.split(".")[0], "property": "data"},
        "inputs": [{"id": "da-link-ratio-ratios--draft", "property": "data",
                    "value": {"revision": revision, "drops": drops}}],
        "state": [], "changedPropIds": ["da-link-ratio-ratios--draft.data"],
    })


def test_layout_and_one_fit_for_full_validated_exclusion_set(editor_factory):
    calls = []
    initial = editor_factory().initial
    editor = editor_factory(lambda drops: (calls.append(drops), initial)[1],
                            allowed=(("2020", "3"), ("2021", "3")), drops=(("2020", "3"),))
    app = _app(editor)
    layout = app.server.test_client().get("/_dash-layout").get_data(as_text=True)
    assert '"aria-pressed":"true"' in layout
    assert "Unavailable" in layout
    assert "Unobserved" in layout
    assert not calls
    response = _request(app, 1, [["2020", "3"], ["2021", "3"]])
    assert response.status_code == 200
    packet = response.json["response"]["da-link-ratio-ratios--response"]["data"]
    assert packet["revision"] == 1 and "error" not in packet
    assert calls == [(('2020', '3'), ('2021', '3'))]


@pytest.mark.parametrize("drops", [None, ["2020|3"], [["2020", 3]], [["2020", "6"]],
                                   [["2020", "3"], ["2020", "3"]]])
def test_invalid_drops_never_call_fit(editor_factory, drops):
    calls = []
    app = _app(editor_factory(calls.append))
    response = _request(app, 1, drops)
    assert response.status_code == 200
    packet = response.json["response"]["da-link-ratio-ratios--response"]["data"]
    assert packet["revision"] == 1 and "error" in packet
    assert not calls


@pytest.mark.parametrize("cell", [("2020", "6"), ("2021", "6"), ("2099", "3")])
def test_only_observed_numeric_cells_are_editable(editor_factory, cell):
    with pytest.raises(ValueError, match="observed numeric"):
        _app(editor_factory(allowed=(cell,)))


def test_detached_results_are_rejected(editor_factory):
    editor = editor_factory()
    with pytest.raises(ValueError, match="results block"):
        create_app(Dashboard("Test", "Sample", [Page("fit", "Fit", [editor])]))


def test_separated_emergence_is_mounted_once_and_uses_the_same_fit(editor_factory):
    editor = replace(editor_factory(), separate_emergence=True)
    page = Page("emergence", "Emergence", [editor.emergence_block()])
    app = _app(editor, (page,))
    client = app.server.test_client()
    layout = client.get("/_dash-layout")
    assert layout.status_code == 200
    assert layout.get_data(as_text=True).count('"type":"Graph"') == 1
    assert _request(app, 1, [["2020", "3"]]).json["response"]["da-link-ratio-ratios--response"]["data"]["figure"]


def test_separated_emergence_requires_its_matching_block(editor_factory):
    editor = replace(editor_factory(), separate_emergence=True)
    with pytest.raises(ValueError, match="matching LinkRatioTriangle"):
        _app(editor)
    with pytest.raises(ValueError, match="only one emergence block"):
        _app(editor, (Page("emergence", "Emergence", [editor.emergence_block(), editor.emergence_block()]),))


def test_editor_ids_cannot_collide_with_another_editors_results_status(editor_factory):
    first = editor_factory(key="ratios")
    second = editor_factory(key="ratios-results")
    app = create_app(Dashboard("Test", "Sample", (
        Page("fit", "Fit", [first, second]),
        Page("results", "Results", [first.results_block(), second.results_block()]),
    )))
    response = app.server.test_client().get("/_dash-layout")
    assert response.status_code == 200


def test_failed_refresh_keeps_packet_free_of_partial_evidence(editor_factory):
    initial = editor_factory().initial
    app = _app(editor_factory(lambda _: replace(initial, factors={"LDF": (1.25,)})))
    response = _request(app, 1, [["2020", "3"]])
    packet = response.json["response"]["da-link-ratio-ratios--response"]["data"]
    assert set(packet) == {"revision", "error"}


@pytest.mark.parametrize(
    "absolute_label,relative_label",
    [("Reserve (EUR)", "Reserve (% premium)"), ("Reserve", "Reserve")],
)
def test_linked_results_switch_basis_with_same_fields(
    editor_factory, absolute_label, relative_label
):
    expect = pytest.importorskip("playwright.sync_api").expect
    from test_dash_browser import browser, navigate

    editor = editor_factory()
    calls = []

    def results(label, value_format, value):
        return DataTable(
            "ratios-output",
            "Results",
            (
                TableColumn("uwy", "UWY"),
                TableColumn("method", "Method"),
                TableColumn("reserve", label, value_format),
            ),
            ({"uwy": "2020", "method": "CL", "reserve": value},),
        )

    initial = replace(
        editor.initial,
        results=results(absolute_label, "amount", 1250),
        relative_results=results(relative_label, "percent", 0.125),
        method_values={"2020": {"CL": {}, "BF": {}}},
    )

    def fit(draft):
        calls.append(draft)
        return initial

    editor = replace(
        editor,
        initial=initial,
        fit=fit,
        controls=LinkRatioControls((), ("3", "6"), {"2020": 0.6}),
    )
    app = _app(editor, (Page("apriori", "A priori", [editor.apriori_block()]),))
    with browser(app, (1280, 900)) as (page, *_):
        section = navigate(page, "Results")
        header = section.locator('.ag-header-cell[col-id="reserve"] .ag-header-cell-text')
        cell = section.locator('.ag-row .ag-cell[col-id="reserve"]')
        expect(header).to_have_text(absolute_label)
        expect(cell).to_have_text("1,250")

        section.get_by_text("Relative", exact=True).click()
        expect(header).to_have_text(relative_label)
        expect(cell).to_have_text("12.5%")

        section.get_by_text("Absolute", exact=True).click()
        expect(header).to_have_text(absolute_label)
        expect(cell).to_have_text("1,250")
        assert not calls
