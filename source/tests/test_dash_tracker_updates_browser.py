"""Live tracker selection updates the mounted plot without hiding evidence."""

import pytest
from playwright.sync_api import expect

from test_dash_browser import browser, choose, navigate


@pytest.mark.parametrize("destination", ["Incurred Tracker", "Premium Tracker"])
def test_year_change_leaves_the_existing_tracker_visible_and_updates_in_place(destination):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    def no_calculation(_):
        pytest.fail("Changing display choices must not recalculate")

    with browser(create_demo_app(calculate=no_calculation), (1280, 760)) as (page, *_):
        section = navigate(page, destination)
        selected = section.locator('.da-uwy-row[aria-pressed="true"]')
        expect(selected).to_have_attribute("data-uwy", "2026")
        plot = section.locator(".js-plotly-plot")
        plot.wait_for()
        page.wait_for_function("document.querySelector('.da-page:not([hidden]) .js-plotly-plot')?._fullLayout")
        target = section.locator('.da-uwy-row[data-uwy="2018"]')
        target.scroll_into_view_if_needed()
        page.evaluate("""() => {
            const section = document.querySelector('.da-page:not([hidden])');
            const nav = section.querySelector('.da-navigator');
            const graph = section.querySelector('.js-plotly-plot');
            window.tracker = {nav, graph, scrollTop: nav.scrollTop,
                              mini: nav.querySelector('[data-uwy="2018"] img')};
            const original = window.fetch;
            window.fetch = async (...args) => {
                const response = await original(...args);
                const request = JSON.parse(args[1]?.body || '{}');
                if (!request.output?.includes('"part":"response"')) return response;
                const payload = await response.clone().json();
                window.tracker.payload = Object.values(payload.response)[0].data;
                await new Promise(resolve => { window.tracker.release = resolve; });
                return response;
            };
        }""")
        target.click()
        page.wait_for_function("typeof window.tracker.release === 'function'")
        try:
            expect(plot).to_be_visible()
            expect(selected).to_have_attribute("data-uwy", "2026")
        finally:
            page.evaluate("window.tracker.release(); delete window.tracker.release")
        expect(selected).to_have_attribute("data-uwy", "2018")
        expect(section.locator(".da-tracker-summary")).to_contain_text("UWY 2018")
        state = page.evaluate("""() => {
            const {nav, graph, scrollTop, mini, payload} = window.tracker;
            return {navigatorMounted: nav.isConnected, graphMounted: graph.isConnected,
                    historyMounted: mini.isConnected,
                    scroll: nav.scrollTop === scrollTop,
                    focused: document.activeElement === mini.closest('button'),
                    bodyIntact: !payload.body,
                    figureOnly: payload.updates.filter(([, props]) => props.figure).length === 1,
                    clickCountsIntact: !payload.updates.some(([, props]) => 'n_clicks' in props)};
        }""")
        assert all(state.values()), state
        page.wait_for_function("window.tracker.graph.data.find(t => t.name === '2018')?.showlegend === true")

        with page.expect_response(lambda r: r.request.method == 'POST' and '"part":"response"' in (r.request.post_data or '')):
            choose(page, section.locator(".da-view"), "uwy", "2020")
        page.wait_for_function("typeof window.tracker.release === 'function'")
        page.evaluate("window.tracker.release(); delete window.tracker.release")
        expect(selected).to_have_attribute("data-uwy", "2020")
        page.wait_for_function("window.tracker.graph.data.find(t => t.name === '2020')?.showlegend === true")


@pytest.mark.parametrize(
    "destination,new_key,new_value,final_year",
    [("Incurred Tracker", "uwy", "2020", "2020"),
     ("Premium Tracker", "measure", "GEP", "2018")],
)
def test_delayed_response_cannot_overwrite_newer_tracker_evidence(
    destination, new_key, new_value, final_year,
):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (1280, 760)) as (page, *_):
        section = navigate(page, destination)
        summary = section.locator(".da-tracker-summary")
        selected = section.locator('.da-uwy-row[aria-pressed="true"]')
        expect(summary).to_contain_text("UWY 2026")
        page.evaluate("""() => {
            const original = window.fetch;
            window.fetch = async (...args) => {
                const request = JSON.parse(args[1]?.body || '{}');
                const response = await original(...args);
                if (request.output?.includes('"part":"response"') && !window.releaseOldYear &&
                    request.state.flat().some(input => input.id?.key === 'uwy' && input.value === '2018')) {
                    await new Promise(resolve => { window.releaseOldYear = resolve; });
                    // Let the browser process the released fetch and render its response.
                    response.clone().text().then(() => requestAnimationFrame(() =>
                        requestAnimationFrame(() => { window.oldYearDelivered = true; })));
                }
                return response;
            };
        }""")
        view = section.locator(".da-view")
        choose(page, view, "uwy", "2018")
        page.wait_for_function("typeof window.releaseOldYear === 'function'")
        try:
            choose(page, view, new_key, new_value)
            expect(summary).to_contain_text(f"UWY {final_year}")
            expect(selected).to_have_attribute("data-uwy", final_year)
            if new_key == "measure":
                expect(section.locator(".da-navigator-head")).to_contain_text("GEP")
            plot = section.locator(".js-plotly-plot")
            page.wait_for_function(
                "year => document.querySelector('.da-page:not([hidden]) .js-plotly-plot')"
                "?.data?.some(t => t.name === year && t.showlegend === true)",
                arg=final_year,
            )
            chart = plot.evaluate("node => JSON.stringify([node.data, node.layout.yaxis])")
        finally:
            page.evaluate("window.releaseOldYear()")
        page.wait_for_function("window.oldYearDelivered === true")
        assert f"UWY {final_year}" in summary.inner_text()
        assert selected.get_attribute("data-uwy") == final_year
        assert plot.evaluate("node => JSON.stringify([node.data, node.layout.yaxis])") == chart


@pytest.mark.parametrize("destination", ["Incurred Tracker", "Premium Tracker"])
def test_newer_dropdown_year_wins_while_a_row_click_is_pending(destination):
    from reserving_studio_dashboard.examples.reference import create_demo_app

    with browser(create_demo_app(), (1280, 760)) as (page, *_):
        section = navigate(page, destination)
        summary = section.locator(".da-tracker-summary")
        expect(summary).to_contain_text("UWY 2026")
        page.evaluate("""() => {
            const original = window.fetch;
            window.rowEvidenceRequests = [];
            window.fetch = async (...args) => {
                const request = JSON.parse(args[1]?.body || '{}');
                const rowNavigation = request.outputs?.id?.part === 'control' &&
                    request.changedPropIds?.some(id => id.includes('"part":"row"'));
                const year = request.outputs?.id?.part === 'response' &&
                    request.state.flat().find(input => input.id?.key === 'uwy')?.value;
                if (year) window.rowEvidenceRequests.push(year);
                const response = await original(...args);
                if (!window.releaseRow && (rowNavigation || year === '2018')) {
                    await new Promise(resolve => { window.releaseRow = resolve; });
                    response.clone().text().then(() => requestAnimationFrame(() =>
                        requestAnimationFrame(() => { window.rowResponseDelivered = true; })));
                }
                return response;
            };
        }""")
        section.locator('.da-uwy-row[data-uwy="2018"]').click()
        page.wait_for_function("typeof window.releaseRow === 'function'")
        try:
            choose(page, section.locator(".da-view"), "uwy", "2020")
            expect(summary).to_contain_text("UWY 2020")
            previous_requests = page.evaluate("window.rowEvidenceRequests")
        finally:
            page.evaluate("window.releaseRow()")
        page.wait_for_function("window.rowResponseDelivered === true")
        assert section.get_by_role("button", name="Underwriting Year: 2020").is_visible()
        assert "UWY 2020" in summary.inner_text()
        assert page.evaluate("window.rowEvidenceRequests") == previous_requests == ["2018", "2020"]
