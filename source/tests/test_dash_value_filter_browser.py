"""Exercise the opt-in records filter in the real Community grid."""

import json
import re

from playwright.sync_api import expect

import reserving_studio_dashboard as rsd
from test_dash_browser import browser


def records_app():
    table = rsd.DataTable(
        'records', 'Records',
        [rsd.TableColumn('segment', 'Segment', filter='values'),
         rsd.TableColumn('ref', 'Reference'),
         rsd.TableColumn('amount', 'Amount', 'amount')],
        [
            {'segment': 'Group 10', 'ref': 'A', 'amount': 24},
            {'segment': 'Group 2', 'ref': 'B', 'amount': -10},
            {'segment': 'Other', 'ref': 'C', 'amount': 5},
            {'segment': 'Group 2', 'ref': 'D', 'amount': 11},
            {'segment': None, 'ref': 'E', 'amount': 12},
            {'segment': '', 'ref': 'F', 'amount': 0},
            {'segment': 0, 'ref': 'G', 'amount': 18},
        ],
    )
    dashboard = rsd.Dashboard('Records', 'Synthetic', [rsd.Page('overview', 'Overview', [table])])
    return rsd.create_app(dashboard)


def open_filter(page, field='segment'):
    header = page.locator(f'.da-record-table .ag-header-cell[col-id="{field}"]')
    header.hover()
    header.locator('.ag-header-cell-filter-button').click()
    return header, page.locator('.ag-popup .ag-filter')


def references(page):
    return page.locator('.da-record-table .ag-center-cols-container [col-id="ref"]')


def test_values_filter_hides_rows_and_clears_via_grid_api():
    with browser(records_app()) as (page, *_):
        rows = references(page)
        expect(rows).to_have_text(list('ABCDEFG'))
        header, popup = open_filter(page)
        checkbox = popup.get_by_role('checkbox', name='Group 2', exact=True)
        expect(checkbox).to_be_checked()
        checkbox.uncheck()
        expect(rows).to_have_text(list('ACEFG'))
        filtered = re.compile(r'\bag-header-cell-filtered\b')
        expect(header).to_have_class(filtered)
        checkbox.check()
        expect(rows).to_have_text(list('ABCDEFG'))
        expect(header).not_to_have_class(filtered)
        checkbox.uncheck()
        grid_api(page, 'api => api.setFilterModel(null)')
        expect(rows).to_have_text(list('ABCDEFG'))
        expect(checkbox).to_be_checked()
        expect(header).not_to_have_class(filtered)
        bundles = page.evaluate('performance.getEntriesByType("resource").map(entry => entry.name)')
        assert any(url.endswith('/async-community.js') for url in bundles)
        assert not any('/async-enterprise.js' in url for url in bundles)


def grid_api(page, operation):
    grid_id = page.locator('.da-record-table').get_attribute('id')
    return page.evaluate(f'async id => ({operation})(await dash_ag_grid.getApiAsync(id))', grid_id)


def test_search_filters_immediately_and_select_all_touches_only_matches():
    with browser(records_app()) as (page, *_):
        rows = references(page)
        _, popup = open_filter(page)
        search = popup.get_by_role('searchbox', name='Search values')
        options = popup.get_by_role('group', name='Values').get_by_role('checkbox')
        expect(options).to_have_count(5)
        expected_order = ['(Blanks)', '0', 'Group 2', 'Group 10', 'Other']
        for index, name in enumerate(expected_order):
            expect(options.nth(index)).to_have_accessible_name(name)

        select_all = popup.get_by_role('checkbox', name='Select all')
        search.fill('gRoUp')
        expect(options).to_have_count(2)
        expect(rows).to_have_text(list('ABD'))
        select_all.uncheck()
        expect(rows).to_have_count(0)
        options.first.check()
        assert select_all.evaluate('(input) => input.indeterminate')
        expect(rows).to_have_text(list('BD'))
        select_all.check()
        expect(rows).to_have_text(list('ABD'))
        search.fill('no matching value')
        expect(options).to_have_count(0)
        expect(select_all).to_be_disabled()
        expect(rows).to_have_count(0)

        search.clear()
        expect(options).to_have_count(5)
        expect(rows).to_have_count(0)
        select_all.check()
        expect(rows).to_have_text(list('ABCDEFG'))
        select_all.uncheck()
        expect(rows).to_have_count(0)
        popup.get_by_role('checkbox', name='(Blanks)', exact=True).check()
        expect(rows).to_have_text(['E', 'F'])
        popup.get_by_role('button', name='Reset').click()
        expect(rows).to_have_text(list('ABCDEFG'))


def test_values_filter_keyboard_and_reopening():
    with browser(records_app()) as (page, *_):
        header = page.locator('.da-record-table .ag-header-cell[col-id="segment"]')
        header.press('Control+Enter')
        popup = page.locator('.ag-popup .ag-filter')
        search = popup.get_by_role('searchbox', name='Search values')
        expect(search).to_be_focused()
        page.keyboard.type('Other')
        expect(search).to_have_value('Other')
        page.keyboard.press('Tab')
        select_all = popup.get_by_role('checkbox', name='Select all')
        expect(select_all).to_be_focused()
        page.keyboard.press('Space')
        expect(references(page)).to_have_count(0)
        page.keyboard.press('Escape')
        expect(popup).not_to_be_visible()
        expect(header).to_be_focused()

        _, popup = open_filter(page)
        expect(popup.get_by_role('searchbox', name='Search values')).to_have_value('')
        expect(popup.get_by_role('checkbox', name='Other', exact=True)).not_to_be_checked()


def test_search_selection_round_trips_via_grid_model():
    with browser(records_app()) as (page, *_):
        rows = references(page)
        header, popup = open_filter(page)
        search = popup.get_by_role('searchbox', name='Search values')
        search.fill('gRoUp')
        expect(rows).to_have_text(list('ABD'))
        expect(header).to_have_class(re.compile(r'\bag-header-cell-filtered\b'))
        popup.get_by_role('checkbox', name='Group 10', exact=True).uncheck()
        expect(rows).to_have_text(list('BD'))
        search.clear()
        expect(popup.get_by_role('checkbox', name='Other', exact=True)).not_to_be_checked()
        expect(rows).to_have_text(list('BD'))
        saved = json.dumps(grid_api(page, 'api => api.getFilterModel()'))
        search.fill('Other')
        expect(rows).to_have_text(['C'])
        grid_api(page, 'api => api.setFilterModel(null)')
        expect(rows).to_have_text(list('ABCDEFG'))
        expect(header).not_to_have_class(re.compile(r'\bag-header-cell-filtered\b'))
        expect(popup.get_by_role('checkbox', name='Other', exact=True)).to_be_checked()
        search.clear()
        grid_api(page, f'api => api.setFilterModel({saved})')
        expect(rows).to_have_text(list('BD'))
        expect(popup.get_by_role('checkbox', name='Group 2', exact=True)).to_be_checked()
        expect(popup.get_by_role('checkbox', name='Group 10', exact=True)).not_to_be_checked()
        expect(search).to_have_value('')


def test_editing_search_replaces_matches_and_enter_closes_without_resetting():
    with browser(records_app()) as (page, *_):
        rows = references(page)
        header, popup = open_filter(page)
        search = popup.get_by_role('searchbox', name='Search values')
        search.fill('Group')
        expect(rows).to_have_text(list('ABD'))
        search.fill('blanks')
        expect(rows).to_have_text(list('EF'))
        search.press('Enter')
        expect(popup).not_to_be_visible()
        expect(header).to_be_focused()
        _, popup = open_filter(page)
        expect(search).to_have_value('')
        expect(popup.get_by_role('checkbox', name='(Blanks)', exact=True)).to_be_checked()
        expect(popup.get_by_role('checkbox', name='0', exact=True)).not_to_be_checked()
        expect(rows).to_have_text(list('EF'))


def test_values_filter_updates_options_after_row_replacement():
    with browser(records_app()) as (page, *_):
        rows = references(page)
        _, popup = open_filter(page)
        popup.get_by_role('checkbox', name='Other', exact=True).uncheck()
        grid_api(page, '''api => api.setGridOption('rowData', [
            {segment: 'Group 2', ref: 'B', amount: -10},
            {segment: 'New', ref: 'H', amount: 0}
        ])''')
        expect(rows).to_have_text(['B'])
        expect(popup.get_by_role('checkbox', name='Other', exact=True)).to_have_count(0)
        expect(popup.get_by_role('checkbox', name='Group 2', exact=True)).to_be_checked()
        expect(popup.get_by_role('checkbox', name='New', exact=True)).not_to_be_checked()
        popup.get_by_role('searchbox', name='Search values').fill('New')
        expect(rows).to_have_text(['H'])
        grid_api(page, '''api => api.setGridOption('rowData', [
            {segment: 'Group 2', ref: 'B', amount: -10},
            {segment: 'New', ref: 'H', amount: 0},
            {segment: 'Other', ref: 'C', amount: 5}
        ])''')
        expect(rows).to_have_text(['H'])
        popup.get_by_role('button', name='Reset').click()
        expect(rows).to_have_text(['B', 'H', 'C'])


def test_search_matches_literal_substrings_with_unicode_case_folding():
    with browser(records_app()) as (page, *_):
        grid_api(page, '''api => api.setGridOption('rowData', [
            {segment: 'ΟΣ', ref: 'End'}, {segment: 'σ', ref: 'Lower'},
            {segment: 'A+B', ref: 'Literal'}, {segment: 'AAAB', ref: 'Not literal'}
        ])''')
        _, popup = open_filter(page)
        search = popup.get_by_role('searchbox', name='Search values')
        search.fill('Σ')
        expect(references(page)).to_have_text(['End', 'Lower'])
        model = grid_api(page, 'api => api.getFilterModel()')
        assert set(model['segment']['values']) == {'ΟΣ', 'σ'}
        search.fill('a+b')
        expect(references(page)).to_have_text(['Literal'])


def test_values_filter_distinguishes_literal_blanks_from_missing_values():
    with browser(records_app()) as (page, *_):
        grid_api(page, '''api => api.setGridOption('rowData', [
            {segment: null, ref: 'Missing'},
            {segment: '', ref: 'Empty'},
            {segment: '(Blanks)', ref: 'Literal'}
        ])''')
        _, popup = open_filter(page)
        missing = popup.get_by_role('checkbox', name='(Blanks)', exact=True)
        literal = popup.get_by_role('checkbox', name='"(Blanks)"', exact=True)
        expect(missing).to_have_count(1)
        expect(literal).to_be_checked()
        literal.uncheck()
        expect(references(page)).to_have_text(['Missing', 'Empty'])
        literal.check()
        missing.uncheck()
        expect(references(page)).to_have_text(['Literal'])


def test_values_filter_coexists_with_native_conditions_sorting_and_formatting():
    with browser(records_app(), (900, 600)) as (page, *_):
        rows = references(page)
        expect(page.locator('.ag-cell.da-negative[col-id="amount"]')).to_have_text('(10)')
        _, popup = open_filter(page, 'ref')
        expect(popup.locator('input[type="text"]').first).to_be_visible()
        page.keyboard.press('Escape')
        _, popup = open_filter(page, 'amount')
        popup.locator('input[type="number"]').first.fill('11')
        expect(rows).to_have_text(['D'])
        page.keyboard.press('Escape')
        _, popup = open_filter(page)
        expect(popup.get_by_role('checkbox', name='Other', exact=True)).to_be_checked()
        popup.get_by_role('checkbox', name='Group 2', exact=True).uncheck()
        expect(rows).to_have_count(0)
        popup.get_by_role('button', name='Reset').click()
        expect(rows).to_have_text(['D'])
        page.keyboard.press('Escape')
        grid_api(page, 'api => api.setFilterModel(null)')
        page.locator('.da-record-table .ag-header-cell[col-id="amount"] .ag-header-cell-text').click()
        expect(rows).to_have_text(list('BFCDEGA'))
