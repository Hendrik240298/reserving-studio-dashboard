"""Native comparative UWY navigator and offline interaction acceptance."""

from dataclasses import replace

import panel as pn
from bokeh.document import Document
from panel.links import Callback
from panel_dashboard.demo import build_demo_definition


def tracker():
    block = build_demo_definition().tabs[0].blocks[0]
    from dashboard.blocks import TrackerPanel

    assert isinstance(block, TrackerPanel)
    return block


def test_native_value_and_select_target_only():
    from panel_dashboard.navigator import build_uwy_navigator

    block = tracker()
    selector = pn.widgets.Select(
        options=[r.uwy for r in block.rows], value=block.rows[-1].uwy
    )
    navigator = build_uwy_navigator(block, selector)
    assert navigator.value == selector.value
    root = pn.Row(navigator, selector).get_root(Document())
    model = navigator._models[root.id][0]
    assert model.data.value == selector.value
    assert model.data.evidence == navigator.evidence
    assert selector not in Callback.registry
    links = Callback.registry[navigator]
    assert len(links) == 1
    assert links[0].target is selector
    assert links[0].bidirectional
    assert links[0].properties == {"value": "value"}
    assert len(model.data.js_property_callbacks["change:value"]) >= 1


def test_comparative_evidence_safe_labels_gaps_and_empty_states():
    from html.parser import HTMLParser

    from panel_dashboard.navigator import build_uwy_navigator

    class Tags(HTMLParser):
        def __init__(self, text):
            super().__init__()
            self.tags = []
            self.feed(text)

        def handle_starttag(self, tag, attrs):
            self.tags.append((tag, dict(attrs)))

    block = tracker()
    # Fault injection into the approved synthetic fixture, not new evidence.
    row = replace(
        block.rows[0],
        uwy='<2026 & "x">',
        ratio=1.75,
        primary_value=None,
        development=(0, None, 0.5, 0.75),
    )
    zero = replace(block.rows[1], ratio=0, primary_value=0, development=())
    missing = replace(block.rows[2], ratio=None, development=(None, None))
    block = replace(
        block,
        rows=[row, zero, missing],
        primary_label="<Incurred>",
        first_sparkline_label="Known & observed",
    )
    nav = build_uwy_navigator(
        block, pn.widgets.Select(options=[r.uwy for r in block.rows], value=zero.uwy)
    )
    parsed = Tags(nav.evidence)
    buttons = [attrs for tag, attrs in parsed.tags if tag == "button"]
    assert [b["data-uwy"] for b in buttons] == [r.uwy for r in block.rows]
    assert [b["aria-pressed"] for b in buttons] == ["false", "true", "false"]
    assert all(b["type"] == "button" and b["tabindex"] == "0" for b in buttons)
    assert "&lt;Incurred&gt;" in nav.evidence and "Known &amp; observed" in nav.evidence
    assert "175.0%" in nav.evidence and "0.0%" in nav.evidence
    assert "No observations" in nav.evidence and "Not available" in nav.evidence
    assert "<Incurred>" not in nav.evidence
    paths = [a["d"] for t, a in parsed.tags if t == "path"]
    assert paths[0].count("M") == 2 and paths[0].count("L") == 1
    assert "width:100.000%" in nav.evidence
    assert "width:0.000%" in nav.evidence
    assert any(t == "circle" and a.get("data-value") == "0" for t, a in parsed.tags)
    premium = replace(
        block,
        show_ratio=False,
        first_sparkline_label="GWP",
        second_sparkline_label="GEP",
    )
    premium_nav = build_uwy_navigator(
        premium, pn.widgets.Select(options=[r.uwy for r in block.rows], value=row.uwy)
    )
    assert "Loss ratio" not in premium_nav.evidence
    assert ">GWP<" in premium_nav.evidence and ">GEP<" in premium_nav.evidence
    assert len([a for t, a in Tags(premium_nav.evidence).tags if t == "svg"]) == 6
    empty = build_uwy_navigator(replace(block, rows=[]), pn.widgets.Select(options=[]))
    assert "No underwriting years available" in empty.evidence


def test_pandas_missing_values_remain_unknown_in_native_evidence():
    import pandas as pd
    from panel_dashboard.navigator import build_uwy_navigator

    block = tracker()
    row = replace(
        block.rows[0],
        ratio=pd.NA,
        primary_value=pd.NA,
        development=(0, pd.NA, float("nan"), 0.5),
    )
    block = replace(block, rows=[row])
    navigator = build_uwy_navigator(
        block, pn.widgets.Select(options=[row.uwy], value=row.uwy)
    )
    assert navigator.evidence.count("Not available") == 2
    assert navigator.evidence.count("<circle ") == 2
    assert 'data-value="0"' in navigator.evidence


def test_offline_five_bidirectional_mappings_keyboard_and_evidence():
    """Real file:// probe, networking disabled; no Python server or JS overlay."""
    from pathlib import Path

    from panel_dashboard.navigator import build_uwy_navigator
    from panel_dashboard.offline import save_offline
    from playwright.sync_api import expect, sync_playwright

    block = tracker()
    values = [r.uwy for r in block.rows]
    assert len(values) == 5
    selector = pn.widgets.Select(
        label="Native underwriting year",
        options={f"UWY {v}": v for v in values},
        value=values[1],
    )
    nav = build_uwy_navigator(block, selector)
    # Binding demonstrates that row navigation still triggers native embedding.
    output = pn.pane.Markdown(
        pn.bind(lambda value: f"Analytical selection: **{value}**", selector)
    )
    edge_rows = [
        replace(
            block.rows[0], ratio=None, primary_value=None, development=(None, None)
        ),
        replace(
            block.rows[1], ratio=0, primary_value=0, development=(0, None, 0.5, 0.75)
        ),
    ]
    edges = replace(block, rows=edge_rows)
    edge_select = pn.widgets.Select(options=[r.uwy for r in edge_rows])
    edge_nav = build_uwy_navigator(edges, edge_select)
    premium = replace(
        edges,
        show_ratio=False,
        first_sparkline_label="GWP",
        second_sparkline_label="GEP",
        rows=[replace(r, secondary_development=r.development) for r in edge_rows],
    )
    premium_select = pn.widgets.Select(options=[r.uwy for r in edge_rows])
    premium_nav = build_uwy_navigator(premium, premium_select)
    probe = Path("projects/dashboard/code/build/review/panel-parity/navigator-probe")
    probe.mkdir(parents=True, exist_ok=True)
    path = probe / "navigator.html"
    with pn.config.set(safe_embed=True):
        save_offline(
            pn.Column(
                "# Native UWY comparative evidence · synthetic probe",
                selector,
                output,
                pn.Row(
                    pn.Column("### Incurred", nav, width=480),
                    pn.Column(
                        "### Missing, zero and gaps", edge_select, edge_nav, width=480
                    ),
                    pn.Column("### Premium", premium_select, premium_nav, width=480),
                ),
            ),
            path,
        )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            offline=True, viewport={"width": 1920, "height": 1080}
        )
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: (
                requests.append(request.url)
                if request.url.startswith(("http:", "https:"))
                else None
            ),
        )
        page.goto("file://" + str(Path.cwd() / path))
        rows = page.locator(".uwy-row")
        expect(rows).to_have_count(9)
        native = page.locator("select").nth(0)
        for value in values:
            row = rows.filter(has=page.locator(f'.uwy-year:text-is("{value}")')).first
            row.click()
            expect(native).to_have_value(f"UWY {value}")
            expect(row).to_have_attribute("aria-pressed", "true")
            expect(
                page.get_by_text(f"Analytical selection: {value}", exact=True)
            ).to_be_visible()
        for value in values:
            native.select_option(label=f"UWY {value}")
            row = rows.filter(has=page.locator(f'.uwy-year:text-is("{value}")')).first
            expect(row).to_have_attribute("aria-pressed", "true")
            expect(
                page.locator(".uwy-evidence").first.locator('[aria-pressed="true"]')
            ).to_have_count(1)
            expect(
                page.get_by_text(f"Analytical selection: {value}", exact=True)
            ).to_be_visible()
        native.focus()
        page.keyboard.press("Tab")
        first = rows.first
        expect(first).to_be_focused()
        assert first.evaluate("(el) => getComputedStyle(el).outlineWidth") == "3px"
        page.keyboard.press("Enter")
        expect(native).to_have_value(f"UWY {values[0]}")
        page.keyboard.press("Tab")
        page.keyboard.press("Space")
        expect(native).to_have_value(f"UWY {values[1]}")
        edge = page.locator(".uwy-evidence").nth(1)
        expect(edge.locator(".uwy-row").nth(0)).to_contain_text("Not available")
        expect(edge.locator(".uwy-row").nth(1)).to_contain_text("0.0%")
        assert edge.locator(".uwy-row").nth(0).locator("circle").count() == 0
        assert (
            edge.locator(".uwy-row").nth(1).locator('circle[data-value="0"]').count()
            == 1
        )
        d = edge.locator(".uwy-row").nth(1).locator("path").get_attribute("d")
        assert d.count("M") == 2 and d.count("L") == 1
        premium_view = page.locator(".uwy-evidence").nth(2)
        expect(premium_view.locator(".uwy-head")).to_have_text("UWYIncurredGWPGEP")
        assert premium_view.locator("svg").count() == 4
        page.screenshot(path=str(probe / "navigator-1920.png"), full_page=True)
        page.set_viewport_size({"width": 3840, "height": 2160})
        page.screenshot(path=str(probe / "navigator-4k.png"), full_page=True)
        assert not errors, errors
        assert not requests, requests
        browser.close()
