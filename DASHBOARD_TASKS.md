# Toolkit roadmap

## First standalone package

- [x] **P0: Consolidate the distributable toolkit.** One Dash runtime and Python namespace, a synthetic actuarial quickstart, and one full reference app. The `0.1.0` wheel was built and tested outside the checkout, including the Chromium quickstart and full reference suite.
- [ ] **P0: Prepare a public tag.** Review the files and reachable Git history on the host checkout. Verify CI on the exact release commit, then attach the CI-built wheel and source archive to `v0.1.0`. The toolkit uses MIT, matching Reserving Studio.

## Implemented capabilities

- Dashboard/Page/View composition with framework-owned AIO callback wiring.
- Data-fed `development_tracker()` and readable `triangle()` helper.
- Custom Plotly figures with explicit dashboard/preserve styling policies.
- Eight analytical pages and a Components gallery. Results shows the native records grid without a calculation form.
- Explicit calculation, approved revisions, last-good retention and session isolation.
- Responsive shared layouts, comparative UWY navigation, native tables and keyboard focus.
- Deterministic neutral synthetic fixture and public loader-validation support.

## Reference app refinements

- [ ] Review the dashboard visually on the target machine. Check density, comparative tracker space and shorter desktop layouts before adjusting typography or navigation.
- [ ] Add an actual-versus-expected regression for a zero expected total; the ratio must not imply a defined denominator.
- [ ] Revisit standalone snapshots separately from live Python calculations. Specify persistence, jobs and deployment only against a concrete application.

## Consumer integration (separate from toolkit release)

- [ ] Correct the linked Results unit headers when switching Absolute/Relative with identical field keys. Add a controlled-editor browser regression that checks both values and headers.
- [ ] Pin the toolkit wheel and verify the consumer on representative Windows workloads.
- [ ] Compare the quarterly workflow against the existing GUI with the same observations and assumptions: factor exclusions, tail controls, BF, and per-UWY CL/BF selections. Display choices must not refit.
- [ ] Verify session restore, rapid-drop batching, and revision-safe **Finalize & Continue** before replacing the existing GUI.

Keep independent package, HTTP and browser verification evidence under ignored `build/verification/`.
