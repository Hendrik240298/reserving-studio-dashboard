(() => {
    const pending = new WeakMap();
    const element = (tag, text, className) => {
        const node = document.createElement(tag);
        if (text != null) node.textContent = text;
        if (className) node.className = className;
        return node;
    };

    function showTable(body, detail) {
        if (detail.note) body.append(element('p', detail.note, 'da-block-description'));
        const table = element('table', null, 'da-cell-detail-table');
        table.createCaption().textContent = detail.title;
        const headers = table.createTHead().insertRow();
        for (const column of detail.columns) {
            const heading = element('th', column.label, column.numeric ? 'da-detail-number' : '');
            heading.scope = 'col';
            headers.append(heading);
        }
        const rows = table.createTBody();
        for (const values of detail.rows) {
            const row = rows.insertRow();
            values.forEach((value, i) => row.append(
                element('td', value, detail.columns[i].numeric ? 'da-detail-number' : '')
            ));
        }
        const scroll = element('div', null, 'da-table-scroll');
        scroll.tabIndex = 0;
        scroll.setAttribute('role', 'region');
        scroll.setAttribute('aria-label', detail.title);
        scroll.append(table);
        body.append(scroll);
    }

    document.addEventListener('click', async event => {
        const button = event.target.closest('.da-cell-detail-button');
        if (!button) return;
        const wrapper = button.closest('.da-cell-details');
        const dialog = wrapper.querySelector('dialog');
        const status = dialog.querySelector('.da-cell-detail-status');
        const body = dialog.querySelector('.da-cell-detail-body');
        const {uwy, age, ageLabel} = button.dataset;
        pending.get(dialog)?.abort();
        const controller = new AbortController();
        pending.set(dialog, controller);
        const isCurrent = () => dialog.isConnected && dialog.open && pending.get(dialog) === controller;
        dialog.querySelector('h2').textContent = `${wrapper.dataset.triangleTitle} · UWY ${uwy} · ${ageLabel}`;
        body.replaceChildren();
        status.textContent = 'Loading cell details…';
        dialog.showModal();
        try {
            const response = await fetch(wrapper.dataset.detailUrl, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({source: wrapper.dataset.detailSource, cell: [uwy, age]}),
                signal: controller.signal,
            });
            if (!response.ok) throw new Error('Unable to load cell details');
            const detail = await response.json();
            if (!isCurrent()) return;
            showTable(body, detail);
            status.textContent = detail.rows.length ? '' : 'No input rows for this cell.';
        } catch (error) {
            if (isCurrent() && error.name !== 'AbortError') {
                status.textContent = 'Unable to load cell details. Close and try again.';
            }
        }
    });

    document.addEventListener('close', event => {
        const dialog = event.target;
        if (!dialog.matches('.da-cell-detail-dialog') || dialog.open) return;
        pending.get(dialog)?.abort();
        pending.delete(dialog);
        dialog.querySelector('.da-cell-detail-body').replaceChildren();
    }, true);

    window.addEventListener('hashchange', () => {
        document.querySelectorAll('.da-cell-detail-dialog[open]').forEach(dialog => dialog.close());
    });
})();
