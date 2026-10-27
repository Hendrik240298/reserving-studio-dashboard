# Toolkit roadmap

## Implemented capabilities

- Dashboard/Page/View composition with framework-owned AIO callback wiring.
- Data-fed `development_tracker()` and readable `triangle()` helper.
- Custom Plotly figures with explicit dashboard/preserve styling policies.
- Eight-page reference in reference navigation order: Details, Triangle Data, Triangle Analysis, Emergence Patterns, Reserving Results, Actual vs Expected, Incurred Tracker, Premium Tracker.
- Explicit calculation, approved revisions, last-good retention and session isolation.
- Responsive shared layouts, comparative UWY navigation, native tables and keyboard focus.
- Deterministic neutral synthetic fixture and public loader-validation support.

## Verification

Current test results, package checks and source-review evidence belong in ignored `build/verification/`. Unit, HTTP and real-browser gates are distinct. Personal design approval is not inferred from test success.

## Open refinements

### Reference composition 0.3.1 — implemented; user visual approval pending

- [x] Match reference navigation order and use the existing observed link-ratio evidence for Triangle Analysis.
- [x] Make Results table-first, move approved headline totals to Details, and place the explicit calculation form after the results table.
- [x] Join tracker selectors and selected-year context into one quiet panel, retaining accessible headings without duplicate visual titles.
- [x] Use a compact in-paper lower-right legend, smaller bottom margin, faint historical cohorts and selected green series for mapped trackers. Preserve custom authored styling.
- [x] Save actual before/after comparisons for incurred tracker, premium tracker and results; inspect the revised rendered screens.
- [x] Pass 281 Dash tests and 281 Panel/static tests with no failures or skips; verify wheel/source/agent-install equality and HTTP/layout/CSS checks.
- [ ] User approval of the visual result against the supplied composition references.

Current evidence: `build/verification/reference-fidelity/current-verification.json`. Comparison images: `comparison-tracker.png`, `comparison-results.png`, `comparison-premium-tracker.png` in that directory. The 0.3.1 package was exercised only in an agent-owned installation target; the host must install using its own interpreter. No host environment changes are claimed. Physical zoom remains outside the measured CSS-viewport checks.

### Analytical workspace theme 0.3.0 — earlier verification

- [x] Neutral grey sidebar with top portfolio context, quiet active navigation and an edge collapse handle.
- [x] Compact labelled control strips and native segmented choices; preserve keyboard navigation.
- [x] Dense chronological triangles and numerical records with explicit units and latest-observed emphasis.
- [x] Large tracker charts paired with aligned UWY evidence, compact magnitude badges and legible mini-histories.
- [x] Reference examples for triangles, premium development and explicit actual-versus-expected evidence.
- [x] Browser interaction/geometry/screenshots at narrow, 1080p, WQHD and 4K sizes; same-page resizing and collapse/reopen.
- [x] Final source/package equality, installation checks and current verification record.
- [x] Independent final visual and code review on the recorded source hashes.

Parent acceptance: 273 Dash tests and 281 Panel/static tests passed with zero failures/skips. All seven pages were exercised at four CSS viewport sizes; 29 integration screenshots are recorded (28 page/viewport combinations plus selected-year evidence). The rebuilt 0.3.0 wheel matches source and the local installation. See `build/verification/photo-workspace/parent-verification.json`. Physical browser zoom is not certified; upstream Plotly deprecation warnings remain nonblocking. Design approval remains the user's decision.

Earlier 0.3.0 independent acceptance: visual review passed all 28 live page/viewport states without blocking findings; code review passed 121 focused tests and two HTTP probe groups without security/correctness findings. Its seven source hashes matched the 0.3.0 source and wheel at that gate, not the later 0.3.1 correction. See `build/verification/photo-workspace/acceptance.json`. Functional or independent review success does not establish user approval of visual fidelity.

### Further work

- [ ] Bound numeric-table density locally on very wide screens.
- [ ] Balance comparative navigator space at large desktop sizes.
- [ ] Consider a compact/collapsible narrow-screen control strip without reducing labels, focus visibility or touch targets.
- [ ] Compare small desktop typography adjustments only after user feedback on optical fidelity.
- [ ] Add an explicit zero-total expected AvE regression for missing ratio/detail, supplementing current nonzero-baseline tests.
- [ ] Tighten minor desktop vertical overshoot without clipping evidence.
- [ ] Consider theme presets and navigation shells only after establishing one good default.
- [ ] Specify persistence, job and deployment requirements against a concrete consuming application.
- [ ] Revisit predefined standalone snapshots separately from live Python calculations.
