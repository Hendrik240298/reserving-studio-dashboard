"""Real app creation and calculation transactions, not screenshot-only stubs."""

import importlib

import pytest

from reserving_studio_dashboard import (
    Calculation,
    Dashboard,
    NumberInput,
    Page,
    TextBlock,
)


def definition():
    return Dashboard(
        "Example",
        "Segment",
        (Page("details", "Details", (TextBlock("Context", ("Example",)),)),),
    )


def find_component(value, identifier):
    if isinstance(value, dict):
        if value.get("props", {}).get("id") == identifier:
            return value["props"]
        for child in value.values():
            result = find_component(child, identifier)
            if result is not None:
                return result
    elif isinstance(value, list):
        for child in value:
            result = find_component(child, identifier)
            if result is not None:
                return result
    return None


def test_app_factory_serves_real_layout_and_preserves_last_good_calculation():
    module = importlib.import_module("reserving_studio_dashboard.app")
    calls = []

    def calculate(params):
        calls.append(params)
        if params["factor"] == 2:
            raise RuntimeError("private backend detail")
        return {"factor": params["factor"]}

    calc = Calculation(
        "model",
        "Assumptions",
        (NumberInput("factor", "Factor", 1, 0.5, 2),),
        calculate,
        {"factor": 1},
    )
    app = module.create_app(definition(), calculation=calc)
    client = app.server.test_client()
    assert client.get("/").status_code == 200
    layout = client.get("/_dash-layout").get_json()
    store = find_component(layout, "dashboard-context")["data"]
    assert app._da_context_loader(store) == {"factor": 1}
    assert not calls
    callback = next(
        v["callback"].__wrapped__
        for k, v in app.callback_map.items()
        if "da-calculation-status" in k
    )
    result = callback(1, 1.2, store)
    assert app._da_context_loader(result[0]) == {"factor": 1.2}
    assert calls == [{"factor": 1.2}]
    from dash import no_update

    failed = callback(2, 2, result[0])
    assert failed[0] is no_update
    assert "private backend detail" not in str(failed)
    assert app._da_context_loader(result[0]) == {"factor": 1.2}
    other = module.create_app(definition(), calculation=calc)
    with pytest.raises(ValueError):
        other._da_context_loader(result[0])
    with pytest.raises(ValueError):
        app._da_context_loader({"token": "forged"})


def test_skip_link_focus_target_does_not_change_the_active_page():
    from dash.exceptions import PreventUpdate

    from reserving_studio_dashboard import create_app

    app = create_app(
        Dashboard(
            "Example",
            "Segment",
            (
                Page("details", "Details", (TextBlock("Context", ("A",)),)),
                Page("da-main", "Analysis", (TextBlock("Evidence", ("B",)),)),
            ),
        )
    )
    navigate = next(
        v["callback"].__wrapped__
        for key, v in app.callback_map.items()
        if "hidden" in key
    )
    assert navigate("#page=da-main")[0] == [True, False]
    with pytest.raises(PreventUpdate):
        navigate("#da-main")


def test_native_panel_is_mounted_only_on_the_named_page():
    from dash import html

    from reserving_studio_dashboard import create_app

    dashboard = Dashboard("Prototype", "Example", (
        Page("main", "Main", (TextBlock("Evidence", ("Unchanged",)),)),
        Page("edit", "Edit", ()),
    ))
    panel = html.Button("Edit factor", id="sample-editor")
    app = create_app(dashboard, page_panels={"edit": panel})
    layout = app.server.test_client().get("/_dash-layout").get_json()
    edit = find_component(layout, {"component": "Navigation", "part": "page", "key": "edit"})
    assert find_component(edit, "sample-editor")["children"] == "Edit factor"
    main = find_component(layout, {"component": "Navigation", "part": "page", "key": "main"})
    assert find_component(main, "sample-editor") is None
    with pytest.raises(ValueError, match="existing pages"):
        create_app(dashboard, page_panels={"missing": panel})
    with pytest.raises(ValueError, match="native Dash components"):
        create_app(dashboard, page_panels={"edit": object()})
