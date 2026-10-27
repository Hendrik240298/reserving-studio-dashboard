"""Preflight regression cases independently found during full parity review."""

from dataclasses import replace

import plotly.graph_objects as go
import pytest
from panel_dashboard.parity import build_parity_definition
from panel_dashboard.renderer import validate_dashboard


def replace_tracker(block):
    definition = build_parity_definition()
    tabs = list(definition.tabs)
    tabs[6] = replace(tabs[6], blocks=[block])
    return replace(definition, tabs=tabs)


def test_mapped_bar_is_rejected_before_panel_initialization():
    tracker = build_parity_definition().tabs[6].blocks[0]
    states = []
    for state in tracker.figure_states:
        original = state.figure.data[0]
        figure = go.Figure(state.figure)
        traces = list(figure.data)
        traces[0] = go.Bar(x=original.x, y=original.y, name=original.name)
        figure = go.Figure(data=traces, layout=figure.layout)
        states.append(replace(state, figure=figure))
    with pytest.raises(ValueError, match="incurred-tracker.*mapped UWY.*Scatter"):
        validate_dashboard(replace_tracker(replace(tracker, figure_states=states)))


def test_integer_uwy_tokens_are_rejected_not_coerced():
    tracker = build_parity_definition().tabs[6].blocks[0]
    controls = list(tracker.controls)
    controls[0] = replace(
        controls[0],
        options=[int(v) for v in controls[0].options],
        selected=int(controls[0].selected),
    )
    rows = [replace(row, uwy=int(row.uwy)) for row in tracker.rows]
    states = [
        replace(
            state, trace_indices={int(k): v for k, v in state.trace_indices.items()}
        )
        for state in tracker.figure_states
    ]
    with pytest.raises(ValueError, match="incurred-tracker.*options/selection.*uwy"):
        validate_dashboard(
            replace_tracker(
                replace(tracker, controls=controls, rows=rows, figure_states=states)
            )
        )


def test_comparative_curves_remain_readable_without_competing_with_selection():
    import panel as pn
    from panel_dashboard.parity import build_parity

    tracker = next(
        scope
        for scope in build_parity()._pd_offline_scopes
        if scope._pd_analytical_scope == "incurred-tracker"
    )
    figure = tracker.select(pn.pane.Plotly)[0].object
    comparisons = [
        trace
        for trace in figure.data
        if trace.name.startswith("UWY ") and trace.opacity != 1
    ]
    assert all(trace.opacity >= 0.5 for trace in comparisons)
