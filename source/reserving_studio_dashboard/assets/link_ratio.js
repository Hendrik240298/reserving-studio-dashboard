/* One in-memory draft per mounted editor. Keep click order even when Dash batches inputs. */
(() => {
    const states = new WeakMap();
    const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    const cellKey = (year, age) => JSON.stringify([year, age]);
    const dash = () => window.dash_clientside;
    function state(root) {
        if (!states.has(root)) {
            const config = JSON.parse(root.dataset.linkRatio);
            states.set(root, {
                config, draft: config.initial, scheduled: false,
                applied: config.applied, selection: {},
            });
        }
        return states.get(root);
    }
    function publish(root, editor) {
        const {draft, config, applied, selection} = editor;
        dash().set_props(config.state_id, {data: {
            revision: draft.revision, draft: structuredClone(draft),
            selection: structuredClone(selection), applied: structuredClone(applied),
        }});
    }
    function submit(root, editor) {
        const {draft, config} = editor;
        draft.revision += 1;
        publish(root, editor);
        const pending = {children: 'Fitting — previous fit shown.'};
        const [editorStatus, ...linkedStatuses] = config.status_ids;
        dash().set_props(editorStatus, {children: ''});
        for (const id of linkedStatuses) dash().set_props(id, pending);
        if (!editor.scheduled) {
            editor.scheduled = true;
            queueMicrotask(() => {
                editor.scheduled = false;
                if (root.isConnected) dash().set_props(config.prefix + 'draft', {data: structuredClone(draft)});
            });
        }
    }
    function paint(root, editor) {
        const {draft, config} = editor;
        const drops = new Set(draft.drops.map(([y, a]) => cellKey(y, a)));
        const fullyExcluded = new Map();
        for (const [year, age] of config.allowed) {
            fullyExcluded.set(year, (fullyExcluded.get(year) ?? true) && drops.has(cellKey(year, age)));
        }
        const range = draft.tail_fit_ages.map(Number);
        for (const button of root.querySelectorAll('button[data-edit]')) {
            const {edit, uwy, age} = button.dataset;
            const pressed = edit === 'row' ? fullyExcluded.get(uwy) :
                edit === 'drop' ? drops.has(cellKey(uwy, age)) :
                edit === 'fit' ? draft.tail_fit_ages.includes(age) : draft.attachment_age === age;
            button.setAttribute('aria-pressed', String(Boolean(pressed)));
            if (edit === 'fit') {
                button.parentElement.dataset.fitRange = String(range.length > 0 &&
                    Number(age) >= Math.min(...range) && Number(age) <= Math.max(...range));
            }
        }
    }
    document.addEventListener('click', event => {
        const button = event.target.closest('button[data-edit]');
        const root = button?.closest('[data-link-ratio]');
        if (!root || !dash()?.set_props) return;
        const current = state(root);
        const {draft, config} = current;
        const {edit, uwy, age} = button.dataset;
        if (edit === 'drop' || edit === 'row') {
            const keys = new Set(draft.drops.map(([y, a]) => cellKey(y, a)));
            const cells = edit === 'row' ? config.allowed.filter(([year]) => year === uwy) : [[uwy, age]];
            const remove = cells.every(([y, a]) => keys.has(cellKey(y, a)));
            for (const [y, a] of cells) {
                if (remove) keys.delete(cellKey(y, a));
                else keys.add(cellKey(y, a));
            }
            draft.drops = config.allowed.filter(([y, a]) => keys.has(cellKey(y, a)));
        } else if (edit === 'fit') {
            const ages = new Set(draft.tail_fit_ages);
            if (!ages.delete(age)) ages.add(age);
            draft.tail_fit_ages = [...ages].sort((a, b) => Number(a) - Number(b));
        } else if (edit === 'attach') {
            draft.attachment_age = draft.attachment_age === age ? null : age;
        } else {
            return;
        }
        paint(root, current);
        submit(root, current);
    });
    const eventsOf = value => Array.isArray(value) ? value : value ? [value] : [];
    // Dash AG Grid 35 emits `value`; some versions document it as `newValue`.
    const editedValue = edit => Object.hasOwn(edit, 'value') ? edit.value : edit.newValue;
    window.daLinkRatio = {
        revision(rootId) {
            const root = document.getElementById(rootId);
            return root ? state(root).draft.revision : null;
        },
        applied(rootId, result) {
            const root = document.getElementById(rootId);
            if (!root || !result || result.error || result.revision !== state(root).draft.revision) return false;
            if (!result.results) return false;
            const current = state(root);
            current.applied = {
                revision: result.revision, draft: structuredClone(current.draft),
                evidence: structuredClone(result.results),
            };
            publish(root, current);
            return true;
        },
        controls(rootId, values) {
            const root = document.getElementById(rootId);
            if (!root) return dash().no_update;
            const current = state(root);
            const {draft, config} = current;
            const choices = Object.fromEntries(config.choices.map((key, index) => [key, values[index]]));
            const apriori = {...draft.apriori};
            // Grid events may be batched. Only consume them when the grid triggered this callback.
            if (dash().callback_context.triggered.some(item => item.prop_id.endsWith('.cellValueChanged'))) {
                for (const edit of eventsOf(values.at(-1))) {
                    const year = String(edit.rowId ?? edit.data?.uwy);
                    if (!Object.hasOwn(apriori, year) || edit.colId !== 'apriori') continue;
                    const value = editedValue(edit);
                    if (typeof value === 'number' && Number.isFinite(value) && value >= 0) {
                        apriori[year] = value / 100;
                    } else {
                        dash().set_props(config.prefix + 'apriori-grid', {
                            rowTransaction: {update: [{uwy: year, apriori: apriori[year] * 100}]}
                        });
                    }
                }
            }
            if (!equal(choices, draft.choices) || !equal(apriori, draft.apriori)) {
                draft.choices = choices;
                draft.apriori = apriori;
                submit(root, current);
            }
            return dash().no_update;
        },
        methods(rootId, events, selection) {
            const next = {...selection};
            for (const edit of eventsOf(events)) {
                const value = editedValue(edit);
                if (edit.colId === 'method' && ['CL', 'BF'].includes(value)) {
                    next[String(edit.rowId ?? edit.data?.uwy)] = value;
                }
            }
            if (equal(next, selection)) return dash().no_update;
            const root = document.getElementById(rootId);
            if (root) {
                const current = state(root);
                current.selection = next;
                publish(root, current);
            }
            return next;
        },
        results(snapshot, selection, mode, current, modes) {
            const cols = modes[mode];
            if (!snapshot || !cols) return [dash().no_update, dash().no_update];
            const rows = snapshot[mode].map(row => {
                const method = selection[row.uwy] ?? row.method;
                return {...row, ...snapshot.methods[row.uwy]?.[method], method};
            });
            // A basis change can reuse field keys but change their units and formatters.
            return [rows, equal(current, cols) ? dash().no_update : cols];
        },
    };
})();
