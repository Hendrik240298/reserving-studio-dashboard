/* Community filter for opt-in categorical record columns. */
(() => {
    const components = window.dashAgGridComponentFunctions ||= {};
    const functions = window.dashAgGridFunctions ||= {};
    const key = value => value == null || value === "" ? null : value;
    const order = new Intl.Collator(undefined, {numeric: true});
    const blankLabel = "(Blanks)";
    function matching(options, query) {
        if (!query) return options;
        // Match literal text with Unicode case folding, including contextual forms like final sigma.
        const pattern = new RegExp(query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "iu");
        return options.filter(value => pattern.test(value ?? blankLabel));
    }
    function label(value) {
        if (value === null) return blankLabel;
        return value === blankLabel || value.startsWith('"') ? JSON.stringify(value) : value;
    }

    components.RsdRecordValueFilter = ({api, column, getValue, model, onModelChange}) => {
        const h = React.createElement;
        const [search, setSearch] = React.useState("");
        const [rowRevision, setRowRevision] = React.useState(0);
        const searchInput = React.useRef(null);
        React.useEffect(() => {
            let frame;
            function focusSearch() {
                cancelAnimationFrame(frame);
                frame = requestAnimationFrame(() => {
                    const input = searchInput.current;
                    if (input?.getClientRects().length) input.focus({preventScroll: true});
                });
            }
            function menuChanged(event) {
                if (event.column !== column || event.key !== "columnFilter") return;
                if (event.visible) focusSearch();
                else {
                    cancelAnimationFrame(frame);
                    setSearch("");
                }
            }
            const rowsChanged = () => setRowRevision(revision => revision + 1);
            api.addEventListener("columnMenuVisibleChanged", menuChanged);
            api.addEventListener("rowDataUpdated", rowsChanged);
            api.addEventListener("cellValueChanged", rowsChanged);
            focusSearch(); // The first popup can open before this listener is mounted.
            return () => {
                cancelAnimationFrame(frame);
                api.removeEventListener("columnMenuVisibleChanged", menuChanged);
                api.removeEventListener("rowDataUpdated", rowsChanged);
                api.removeEventListener("cellValueChanged", rowsChanged);
            };
        }, [api, column]);
        const options = React.useMemo(() => {
            const values = new Set();
            api.forEachNode(node => values.add(key(getValue(node))));
            return [...values].sort((a, b) => order.compare(label(a), label(b)));
        }, [api, getValue, rowRevision]);
        const visible = matching(options, search.trim());
        const selected = new Set(model?.values ?? options);
        const checkedCount = visible.filter(value => selected.has(value)).length;

        // A refresh can temporarily hide options that were explicitly unchecked.
        const selectionScope = () => [...new Set([...(model?.scope ?? []), ...options])];
        function toggle(values, checked) {
            for (const value of values) {
                if (checked) selected.add(value);
                else selected.delete(value);
            }
            const scope = selectionScope();
            onModelChange(scope.every(option => selected.has(option)) ? null : {values: [...selected], scope});
        }
        function searchChanged(text) {
            setSearch(text);
            const query = text.trim();
            if (query) onModelChange({values: matching(options, query), scope: selectionScope()});
        }
        return h("div", {className: "da-value-filter"},
            h("input", {type: "search", "aria-label": "Search values", placeholder: "Search values", value: search, ref: searchInput,
                onChange: event => searchChanged(event.target.value),
                onKeyDown: event => {
                    if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
                    event.preventDefault();
                    event.stopPropagation();
                    api.hidePopupMenu();
                    api.setFocusedHeader(column);
                }
            }),
            h("label", null,
                h("input", {type: "checkbox", checked: visible.length > 0 && checkedCount === visible.length,
                    disabled: visible.length === 0,
                    ref: input => { if (input) input.indeterminate = checkedCount > 0 && checkedCount < visible.length; },
                    onChange: event => toggle(visible, event.target.checked)}),
                "Select all"),
            h("div", {className: "da-value-filter-list", role: "group", "aria-label": "Values"},
                visible.length === 0 ? "No matching values" : visible.map(value => h("label", {key: JSON.stringify(value)},
                    h("input", {type: "checkbox", checked: selected.has(value),
                        onChange: event => toggle([value], event.target.checked)}),
                    h("span", {title: label(value)}, label(value))
                ))),
            h("button", {type: "button", onClick: () => { setSearch(""); onModelChange(null); }}, "Reset")
        );
    };
    functions.rsdRecordValuePass = ({handlerParams, model, node}) =>
        model.values.includes(key(handlerParams.getValue(node)));
})();
