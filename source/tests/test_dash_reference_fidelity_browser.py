"""Photo composition contracts; screenshots supplement, not replace, review."""

import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, navigate

EVIDENCE = Path.cwd() / "build/verification/reference-fidelity/browser"


@pytest.mark.parametrize(
    "width,height", [(1920, 1080), (2560, 1440), (3840, 2160), (600, 1080)]
)
def test_tracker_reference_composition_and_native_paper(width, height):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with browser(create_demo_app(), (width, height)) as (page, *_):
        for label in ("Incurred Tracker", "Premium Tracker"):
            section = navigate(page, label)
            expect(section.locator(".da-uwy-row")).to_have_count(10)
            page.wait_for_function("""() => {
                const p=document.querySelector('.da-page:not([hidden]) .js-plotly-plot');
                return p?._fullLayout && Math.abs(p.clientWidth-p._fullLayout.width)<2
                    && Math.abs(p.clientHeight-p._fullLayout.height)<2;
            }""")
            stem = f"{width}-{label.lower().replace(' ', '-')}"
            page.screenshot(path=str(EVIDENCE / f"{stem}.png"), full_page=True)
            section.locator(".js-plotly-plot").screenshot(
                path=str(EVIDENCE / f"{stem}-native-chart.png")
            )
            geometry = section.evaluate("""e => {
                const box=s=>e.querySelector(s).getBoundingClientRect().toJSON();
                const p=e.querySelector('.js-plotly-plot'), f=p._fullLayout, b=p.getBoundingClientRect();
                const legend=p.querySelector('.legend').getBoundingClientRect();
                return {header:box('.da-view-header'),summary:box('.da-tracker-summary'),
                    chart:box('.da-tracker-plot'),nav:box('.da-navigator'),
                    legend:legend.toJSON(), paper:{top:b.top+f._size.t,bottom:b.top+f._size.t+f._size.h,
                    left:b.left+f._size.l,right:b.left+f._size.l+f._size.w,height:f._size.h},
                    height:f.height,bottomMargin:f.margin.b,orientation:f.legend.orientation,
                    toolbarBottom:p.querySelector('.modebar').getBoundingClientRect().bottom,
                    traces:p.data.filter(t=>/^20\\d\\d$/.test(t.name)).map(t=>({name:t.name,color:t.line.color,
                        opacity:t.opacity,showlegend:t.showlegend,width:t.line.width})),
                    visibleHeader:(()=>{const h=e.querySelector('.da-view-header h2'),r=h.getBoundingClientRect();return h.checkVisibility() && r.width>1 && r.height>1})(),
                    canvas:getComputedStyle(document.querySelector('.da-main')).backgroundColor};
            }""")
            (EVIDENCE / f"{stem}.json").write_text(json.dumps(geometry, indent=2))
            assert geometry["orientation"] == "v", geometry
            assert geometry["bottomMargin"] <= 70
            assert geometry["legend"]["bottom"] <= geometry["paper"]["bottom"] + 1
            assert geometry["legend"]["top"] > geometry["paper"]["top"]
            assert geometry["legend"]["right"] <= geometry["paper"]["right"] + 1
            assert geometry["toolbarBottom"] <= geometry["paper"]["top"]
            assert not geometry["visibleHeader"]
            assert (
                geometry["summary"]["y"]
                - geometry["header"]["y"]
                - geometry["header"]["height"]
                <= 2
            )
            assert geometry["canvas"] != "rgb(255, 255, 255)"
            traces = geometry["traces"]
            assert traces and sum(t["showlegend"] is True for t in traces) == 1
            assert next(t for t in traces if t["showlegend"])["color"] == "#16835b"
            assert all(t["opacity"] <= 0.22 for t in traces if not t["showlegend"])
            if width >= 1920:
                assert geometry["paper"]["height"] / geometry["height"] >= 0.80
                assert (
                    0.68
                    <= geometry["chart"]["width"]
                    / (geometry["chart"]["width"] + geometry["nav"]["width"])
                    <= 0.72
                )
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth + 1"
            )
            if width == 1920:
                section.locator('.da-uwy-row[data-uwy="2021"]').click()
                expect(
                    section.locator('.da-uwy-row[aria-pressed="true"]')
                ).to_have_attribute("data-uwy", "2021")
                page.wait_for_function("""() => {
                    const p=document.querySelector('.da-page:not([hidden]) .js-plotly-plot');
                    return p.data.some(t=>t.name==='2021' && t.showlegend && t.line.color==='#16835b');
                }""")
                page.screenshot(
                    path=str(EVIDENCE / f"{stem}-selected-2021.png"), full_page=True
                )
                section.locator(".js-plotly-plot").screenshot(
                    path=str(EVIDENCE / f"{stem}-selected-2021-native-chart.png")
                )


def test_mapped_preserve_policy_retains_authored_style_and_source():
    import plotly.graph_objects as go

    from reserving_studio_dashboard.rendering import styled_figure

    source = go.Figure(go.Scatter(x=[0, 1], y=[0, 1], name="2026", line_color="purple"))
    source.update_layout(margin_b=123, legend_orientation="h")
    before = source.to_json()
    styled = styled_figure(
        source,
        "preserve",
        selected="2026",
        trace_indices={"2026": 0},
        policy="preserve",
    )
    assert styled.layout.margin.b == 123
    assert styled.layout.legend.orientation == "h"
    assert styled.data[0].line.color == "purple"
    assert source.to_json() == before
