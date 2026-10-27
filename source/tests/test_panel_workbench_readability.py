"""Actual legend/modebar geometry, not just a no-overflow screenshot."""

import pytest
from test_panel_parity_browser import navigate
from test_panel_prototype_browser import browser_page
from test_panel_workbench_browser import (
    artifact as artifact,  # noqa: PLC0414 -- pytest fixture re-export
)
from test_panel_workbench_browser import open_page


def test_narrow_tracker_legends_do_not_overlap_toolbar_or_evidence(artifact):
    with browser_page(viewport={"width": 600, "height": 900}) as (page, errors, remote):
        open_page(page, artifact)
        for tab, component in [
            ("Incurred Tracker", "incurred-tracker"),
            ("Premium Tracker", "premium-development-tracker"),
        ]:
            navigate(page, tab)
            scope = page.locator(f".pd-scope-{component}")
            for unit in ["% Relative", "EUR Absolute"]:
                scope.locator("select").nth(2).select_option(unit)
                plot = scope.locator(".js-plotly-plot")
                page.wait_for_function(
                    "p=>p?._fullLayout && p.querySelector('.legend')",
                    arg=plot.element_handle(),
                )
                geometry = plot.evaluate("""p=>{
                    const l=p.querySelector('.legend').getBoundingClientRect();
                    const m=p.querySelector('.modebar').getBoundingClientRect();
                    const b=p.getBoundingClientRect(), s=p._fullLayout._size;
                    return {legend:l.toJSON(),modebar:m.toJSON(),paper:{left:b.left+s.l,right:b.left+s.l+s.w,top:b.top+s.t,bottom:b.top+s.t+s.h}};
                }""")
                legend, modebar, paper = (
                    geometry[k] for k in ["legend", "modebar", "paper"]
                )
                overlap_toolbar = (
                    legend["left"] < modebar["right"]
                    and legend["right"] > modebar["left"]
                    and legend["top"] < modebar["bottom"]
                    and legend["bottom"] > modebar["top"]
                )
                overlap_evidence = (
                    legend["left"] < paper["right"]
                    and legend["right"] > paper["left"]
                    and legend["top"] < paper["bottom"]
                    and legend["bottom"] > paper["top"]
                )
                assert not overlap_toolbar, geometry
                assert not overlap_evidence, geometry
        assert not errors
        assert not remote


@pytest.mark.parametrize("width,height", [(600, 900), (1920, 1080), (3840, 2160)])
def test_plotly_toolbar_has_visible_keyboard_focus_on_every_chart(
    artifact, width, height
):
    with browser_page(viewport={"width": width, "height": height}) as (
        page,
        errors,
        remote,
    ):
        open_page(page, artifact)
        for tab, title in [
            ("Triangle Analysis", "Incurred link ratios"),
            ("Emergence Patterns", "Incurred emergence"),
            ("Incurred Tracker", "Incurred development"),
            ("Premium Tracker", "Premium development"),
        ]:
            navigate(page, tab)
            card = page.locator(".pd-card").filter(
                has=page.get_by_role("heading", name=title, exact=True)
            )
            button = card.locator(".modebar-btn").first
            button.focus()
            page.keyboard.press("Tab")
            page.keyboard.press("Shift+Tab")
            focus = button.evaluate("""e=>{
                const s=getComputedStyle(e);
                return {active:e.getRootNode().activeElement===e,visible:e.matches(':focus-visible'),style:s.outlineStyle,width:parseFloat(s.outlineWidth),color:s.outlineColor};
            }""")
            assert focus["active"] and focus["visible"], focus
            assert focus["style"] == "solid" and focus["width"] >= 2, focus
            assert focus["color"] == "rgb(22, 131, 91)", focus
            clearance = card.locator(".js-plotly-plot").evaluate("""p=>{
                const b=p.getBoundingClientRect(), m=p.querySelector('.modebar').getBoundingClientRect();
                const buttons=[...p.querySelectorAll('.modebar-btn')].map(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.bottom+parseFloat(s.outlineWidth)+parseFloat(s.outlineOffset);});
                return {paperTop:b.top+p._fullLayout._size.t,modebarBottom:m.bottom,focusBottom:Math.max(...buttons)};
            }""")
            assert clearance["modebarBottom"] <= clearance["paperTop"], clearance
            assert clearance["focusBottom"] <= clearance["paperTop"], clearance
        assert not errors
        assert not remote
