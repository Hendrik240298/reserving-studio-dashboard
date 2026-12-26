# Toolkit roadmap

## First standalone package

- [x] **P0: Consolidate the distributable toolkit.** One Dash runtime and Python namespace, a synthetic actuarial quickstart, and one full reference app. The `0.1.0` wheel was built and tested outside the checkout, including the Chromium quickstart and full reference suite.
- [x] **Publish the standalone toolkit.** `v0.1.0` includes a wheel and source archive on GitHub Releases. The toolkit uses MIT, matching Reserving Studio.

## Implemented capabilities

- Dashboard/Page/View composition with framework-owned AIO callback wiring.
- Data-fed `development_tracker()` and readable `triangle()` helper.
- Custom Plotly figures with explicit dashboard/preserve styling policies.
- Eight analytical pages and a Components gallery. Results shows the native records grid without a calculation form.
- Explicit calculation, approved revisions, last-good retention and session isolation.
- Responsive shared layouts, comparative UWY navigation, native tables and keyboard focus.
- Deterministic neutral synthetic fixture and public loader-validation support.

## Reference app refinements

- [x] Keep narrow navigation content-height across short and tall pages; verify the heading stays anchored while switching pages and that desktop navigation remains beside the workspace.
- [ ] Check the linked Emergence graph's width when a hidden chart is activated after a viewport resize; verify the chart matches its frame without adding a page scrollbar.
- [ ] Review the dashboard visually on the target machine. Check density, comparative tracker space and shorter desktop layouts before adjusting typography or navigation.
- [ ] Add an actual-versus-expected regression for a zero expected total; the ratio must not imply a defined denominator.
- [ ] Revisit standalone snapshots separately from live Python calculations. Specify persistence, jobs and deployment only against a concrete application.

## Table authoring and performance

- [ ] **Next — feature:** Let authors opt in to a table that fills the available viewport space. Keep the compact default and check short and tall viewports in Chromium.
- [ ] **Next — improvement:** Allow explicit per-column display precision without changing existing defaults, underlying values, or missing-value behavior.
- [ ] **Documentation:** Add a synthetic DataFrame-to-table example with explicit units, formats, and missing values.
- [ ] **Performance:** Document that hidden pages still deliver static row data at startup. Benchmark initial load, sort, and filter on representative large tables before considering lazy or server-side loading.

## Consumer integration (separate from toolkit release)

- [x] Correct linked Results headers and numeric formats when switching Absolute/Relative with identical field keys. Browser regressions check both directions without refitting.
- [x] Explain when a failed view update leaves a previous result visible, without showing that warning on initial failure.
- [ ] Pin the toolkit wheel and verify the consumer on representative Windows workloads.
- [ ] Compare the quarterly workflow against the existing GUI with the same observations and assumptions: factor exclusions, tail controls, BF, and per-UWY CL/BF selections. Display choices must not refit.
- [ ] Verify session restore, rapid-drop batching, and revision-safe **Finalize & Continue** before replacing the existing GUI.

Keep independent package, HTTP and browser verification evidence under ignored `build/verification/`.
