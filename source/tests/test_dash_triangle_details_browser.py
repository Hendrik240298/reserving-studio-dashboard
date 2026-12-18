"""Read-only development triangles show the selected input evidence on demand."""

from dataclasses import replace

import pytest
from playwright.sync_api import expect

import reserving_studio_dashboard as rsd
from test_dash_browser import browser, choose
from test_dash_refinement import nodes


def triangle(title, first_claim, second_claim):
    amounts = rsd.DataTable(
        "triangle", title,
        [rsd.TableColumn("uwy", "UWY"), rsd.TableColumn("12", "12 months", "amount"),
         rsd.TableColumn("24", "24 months", "amount")],
        [{"uwy": "2023", "12": 0, "24": 250}, {"uwy": "2024", "12": 100, "24": None}],
    )
    columns = [rsd.TableColumn("claim", "Claim"), rsd.TableColumn("amount", "Incurred (EUR)", "amount")]
    return rsd.triangle(amounts, cell_details={
        ("2023", "12"): rsd.DataTable(
            "inputs", "Claim inputs", columns, [{"claim": first_claim, "amount": 0}],
            description="Prepared input records for this cell.",
        ),
        ("2023", "24"): rsd.DataTable(
            "inputs", "Claim inputs", columns, [{"claim": second_claim, "amount": 250}],
        ),
    })


def review_app(surface, *, calculation=None):
    return rsd.create_app(rsd.Dashboard("Triangle review", "Synthetic", [
        rsd.Page("review", "Review", [surface]),
    ]), calculation=calculation)


def test_cell_opens_only_its_input_table_on_demand():
    app = review_app(triangle("Cumulative incurred", "Synthetic claim A-123", "Synthetic claim B-456"))
    with browser(app, (600, 800)) as (page, _, url, *_):
        payloads = []
        page.on("response", lambda response: (
            payloads.append(response.text()) if response.url.endswith("/_rsd-triangle-detail") else None
        ))
        startup = page.request.get(url + "/_dash-layout").text()
        assert "Synthetic claim" not in startup
        assert not payloads
        first = page.get_by_role("button", name="Details for UWY 2023, 12 months: 0")
        second = page.get_by_role("button", name="Details for UWY 2023, 24 months: 250")
        expect(page.get_by_role("button", name="Details for UWY 2024", exact=False)).to_have_count(0)
        first.click()
        dialog = page.get_by_role("dialog", name="Cumulative incurred · UWY 2023 · 12 months")
        expect(dialog.get_by_role("table", name="Claim inputs")).to_be_visible()
        expect(dialog.get_by_role("columnheader", name="Incurred (EUR)")).to_be_visible()
        expect(dialog.get_by_role("cell", name="Synthetic claim A-123")).to_be_visible()
        expect(dialog.get_by_role("cell", name="0", exact=True)).to_be_visible()
        expect(dialog.get_by_text("Prepared input records for this cell.")).to_be_visible()
        assert len(payloads) == 1 and "Synthetic claim B-456" not in payloads[0]
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(first).to_be_focused()
        page.keyboard.press("Tab")
        expect(second).to_be_focused()
        page.keyboard.press("Enter")
        dialog = page.get_by_role("dialog", name="Cumulative incurred · UWY 2023 · 24 months")
        expect(dialog.get_by_role("cell", name="Synthetic claim B-456")).to_be_visible()
        expect(dialog.get_by_role("cell", name="Synthetic claim A-123")).to_have_count(0)
        assert len(payloads) == 2 and "Synthetic claim A-123" not in payloads[1]
        dialog.get_by_role("button", name="Close").click()
        expect(dialog).to_be_hidden()
        expect(second).to_be_focused()


def test_replacing_a_view_does_not_mix_drill_down_between_measures():
    incurred = triangle("Cumulative incurred", "Claim from incurred", "Other incurred claim")
    paid = triangle("Cumulative paid", "Claim from paid", "Other paid claim")
    views = {"Incurred": incurred, "Paid": paid}
    view = rsd.View(
        "development", "Development",
        lambda choices, _: rsd.ViewResult((rsd.Grid((views[choices["measure"]],), (100,)),)),
        controls=[rsd.Choice("measure", "Measure", tuple(views), "Incurred")],
    )
    app = review_app(view)
    with browser(app) as (page, *_):
        seen = []
        page.on("response", lambda response: (
            seen.append(response.text()) if "_dash-update-component" in response.url else None
        ))
        expect(page.get_by_role("table", name="Cumulative incurred")).to_be_visible()
        assert all("Claim from incurred" not in payload for payload in seen)
        click_cell = page.get_by_role("button", name="Details for UWY 2023, 12 months: 0")
        click_cell.click(timeout=5_000)
        incurred_dialog = page.get_by_role("dialog", name="Cumulative incurred · UWY 2023 · 12 months")
        expect(incurred_dialog.get_by_role("cell", name="Claim from incurred")).to_be_visible()
        page.keyboard.press("Escape")
        choose(page, page.locator(".da-view"), "measure", "Paid")
        expect(page.get_by_role("table", name="Cumulative paid")).to_be_visible()
        expect(page.get_by_role("table", name="Cumulative incurred")).to_have_count(0)
        assert all("Claim from paid" not in payload for payload in seen)
        click_cell.click()
        dialog = page.get_by_role("dialog", name="Cumulative paid · UWY 2023 · 12 months")
        expect(dialog.get_by_role("cell", name="Claim from paid")).to_be_visible()
        expect(dialog.get_by_role("cell", name="Claim from incurred")).to_have_count(0)


@pytest.mark.parametrize("cell", [(2023, "12"), ("2024", "24"), ("9999", "12"), ("2023", "uwy")])
def test_detail_keys_must_name_observed_numeric_cells(cell):
    surface = triangle("Incurred", "First", "Second")
    assert surface.cell_details is not None
    detail = next(iter(surface.cell_details.values()))
    with pytest.raises(ValueError, match="cell_details"):
        rsd.triangle(surface.table, cell_details={cell: detail})


def test_detail_request_rejects_unknown_cells_without_returning_other_details():
    app = review_app(triangle("Incurred", "First input", "Second input"))
    client = app.server.test_client()
    layout = client.get("/_dash-layout").get_json()
    binding = next(node["props"] for node in nodes(layout) if "data-detail-source" in node["props"])
    url, source = binding["data-detail-url"], binding["data-detail-source"]
    assert client.post(url, json={"source": "not the binding", "cell": ["2023", "12"]}).status_code == 400
    assert client.post(url, json={"source": source, "cell": ["2024", "24"]}).status_code == 404
    response = client.post(url, json={"source": source, "cell": ["2023", "12"]})
    assert response.get_json()["rows"] == [["First input", "0"]]
    assert response.headers["Cache-Control"] == "no-store"


def test_view_cell_details_follow_the_approved_result_revision():
    base = triangle("Cumulative incurred", "First", "Second")
    assert base.cell_details is not None
    data = base.cell_details[("2023", "12")]

    def prepare(_choices, context):
        detail = replace(data, rows=[{"claim": "Same input", "amount": context["value"]}])
        return rsd.ViewResult((replace(base, cell_details={("2023", "12"): detail}),))

    calls = []

    def calculate(assumptions):
        calls.append(assumptions)
        return assumptions

    app = review_app(rsd.View("development", "Development", prepare), calculation=rsd.Calculation(
        "prepared", "Scenario", [rsd.NumberInput("value", "Scenario basis", 100, 0, 1000, step=1)],
        calculate, {"value": 100},
    ))
    with browser(app) as (page, *_):
        button = page.get_by_role("button", name="Details for UWY 2023, 12 months: 0")
        button.click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_role("cell", name="100", exact=True)).to_be_visible()
        page.keyboard.press("Escape")
        page.get_by_role("spinbutton", name="Scenario basis").fill("200")
        page.get_by_role("button", name="Calculate", exact=True).click()
        expect(page.locator(".da-result")).to_have_attribute("data-result-revision", "1")
        button.click()
        expect(dialog.get_by_role("cell", name="200", exact=True)).to_be_visible()
        assert calls == [{"value": 200.0}]


def test_late_response_cannot_replace_a_newly_opened_cell():
    app = review_app(triangle("Cumulative incurred", "First input", "Second input"))
    with browser(app) as (page, *_):
        # Delay delivery of a real response past dismissal, even if the request has
        # been cancelled. Only the currently open cell may accept a response.
        page.evaluate("""() => {
            const fetch = window.fetch;
            window.fetch = (url, opts) => {
                if (!String(url).endsWith('/_rsd-triangle-detail') || JSON.parse(opts.body).cell[1] !== '12') {
                    return fetch(url, opts);
                }
                return fetch(url, {...opts, signal: undefined}).then(response => new Promise(resolve => {
                    const read = response.json.bind(response);
                    response.json = async () => {
                        const data = await read();
                        requestAnimationFrame(() => { window.firstDetailDelivered = true; });
                        return data;
                    };
                    window.releaseFirstDetail = () => resolve(response);
                }));
            };
        }""")
        page.get_by_role("button", name="Details for UWY 2023, 12 months: 0").click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_role("status")).to_have_text("Loading cell details…")
        page.wait_for_function("typeof window.releaseFirstDetail === 'function'")
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        page.get_by_role("button", name="Details for UWY 2023, 24 months: 250").click()
        expect(dialog.get_by_role("cell", name="Second input")).to_be_visible()
        page.evaluate("window.releaseFirstDetail()")
        page.wait_for_function("window.firstDetailDelivered === true")
        expect(dialog.get_by_role("cell", name="Second input")).to_be_visible()
        expect(dialog.get_by_role("cell", name="First input")).to_have_count(0)
