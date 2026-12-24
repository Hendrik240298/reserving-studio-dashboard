/* Size the visible primary evidence surface, not the figure or table model. */
(() => {
    const heightProperty = '--da-viewport-height';
    let main;
    let scheduled = 0;
    let observed = [];
    let fitted;

    function schedule() {
        if (!scheduled) scheduled = requestAnimationFrame(measure);
    }

    function observe(elements) {
        const next = elements.filter(Boolean);
        if (next.length === observed.length && next.every((el, i) => el === observed[i])) return;
        resize.disconnect();
        next.forEach(el => resize.observe(el, {box: 'border-box'}));
        observed = next;
    }

    const resize = new ResizeObserver(schedule);
    const mutations = new MutationObserver(schedule);

    function measure() {
        scheduled = 0;
        const pages = main ? main.querySelectorAll(':scope > .da-page[data-primary-evidence]:not([hidden])') : [];
        const page = pages.length === 1 ? pages[0] : null;
        const view = page?.querySelector('.da-view');
        // A view provider can return different evidence for different choices.
        // Only a sole plot or table card qualifies; mixed/stacked views remain compact.
        const evidence = view
            ? view.querySelector('.da-view-content > :only-child:is(.da-plot-card,.da-table-card)')
            : page;
        const pageSurfaces = page?.querySelectorAll('.da-chart-frame,.da-table-scroll:not(dialog *),.da-record-table');
        const surface = pageSurfaces?.length === 1
            ? evidence?.querySelector('.da-chart-frame,.da-table-scroll:not(dialog *),.da-record-table')
            : null;
        if (!surface) {
            if (fitted) {
                fitted.style.removeProperty(heightProperty);
                fitted.closest('.da-page')?.removeAttribute('data-viewport-fit');
            }
            page?.removeAttribute('data-viewport-fit');
            fitted = undefined;
            observe([main, main?.parentElement.querySelector(':scope > .da-sidebar')]);
            return;
        }
        if (surface !== fitted || page !== fitted.closest('.da-page')) {
            fitted?.style.removeProperty(heightProperty);
            fitted?.closest('.da-page')?.removeAttribute('data-viewport-fit');
        }
        fitted = surface;
        page.dataset.viewportFit = 'true';

        const grid = surface.matches('.da-record-table');
        const header = grid ? surface.querySelector('.ag-header') : null;
        const rows = grid ? surface.querySelector('.ag-center-cols-container') : null;
        const sidebar = main.parentElement.querySelector(':scope > .da-sidebar');
        observe([main, sidebar, page, header, rows]);

        // With normal document flow, the end of the page minus the surface's
        // bottom is the result footer, trailing padding and any native panel.
        // Subtract the shell's top so document scrolling doesn't resize evidence.
        const box = surface.getBoundingClientRect();
        let contentEnd = page.getBoundingClientRect().bottom;
        for (let after = page.nextElementSibling; after; after = after.nextElementSibling) {
            if (after.getClientRects().length) {
                contentEnd = after.getBoundingClientRect().bottom + parseFloat(getComputedStyle(after).marginBottom);
            }
        }
        const shellTop = main.parentElement.getBoundingClientRect().top;
        const padding = parseFloat(getComputedStyle(main).paddingBottom);
        const available = Math.floor(document.documentElement.clientHeight - (box.top - shellTop)
            - (contentEnd - box.bottom) - padding);
        let height;
        if (surface.matches('.da-chart-frame')) {
            height = Math.max(matchMedia('(max-width: 820px)').matches ? 500 : 460, available);
        } else if (grid) {
            if (!header || !rows) return;
            const rowHeight = parseFloat(getComputedStyle(surface).getPropertyValue('--da-table-row'));
            // AG Grid retains the size of all displayed (including filtered)
            // rows here even while virtualizing their DOM. Keep header/scrollbars.
            const natural = header.offsetHeight + Math.max(rowHeight, rows.offsetHeight) + 18;
            height = Math.min(natural, Math.max(154, available));
        } else {
            // The native table itself remains naturally sized below this cap.
            height = Math.max(154, available);
        }
        const pixels = `${height}px`;
        if (surface.style.getPropertyValue(heightProperty) !== pixels) {
            surface.style.setProperty(heightProperty, pixels);
        }
    }

    window.daViewportEvidence = () => {
        const next = document.getElementById('da-main');
        if (next !== main) {
            mutations.disconnect();
            main = next;
            if (main) mutations.observe(main, {childList: true, subtree: true});
        }
        schedule();
    };
    window.addEventListener('resize', schedule);
})();
