# Architecture

## Responsibilities

1. Numerical functions perform calculations and return approved result summaries.
2. Preparation functions determine measures, denominators, references, missingness and evidence.
3. Dashboard definitions compose Pages, Views and static/layout blocks.
4. The Dash toolkit renders controls, charts and tables and manages callbacks, loading/errors, responsive sizing and result state.

No separate API service is required: an application can call its Python functions directly.

## Interfaces

`provider(choices, context)` returns coherent evidence. Generic Views return `ViewResult`; `development_tracker()` wraps a provider returning `TrackerData`. `Calculation` binds `calculate(assumptions)` to an explicit button action. Editing assumptions does not run the numerical function.

A Page is a navigation destination. A View is an independently interactive analytical block; one page may contain several views or static evidence only. Standard and custom figures share the same lifecycle.

The explicit `Calculation` context is a bounded, finite JSON summary in a signed envelope. Signatures provide integrity, not encryption. Views identify the approved result revision they rendered. Calculation/provider failures retain the last good evidence. Views update independently, not as a cross-page atomic transaction.

Tracker row clicks and dropdown selections set the year in the browser, without a navigation request to the server. Each View numbers its display requests in the browser. Python prepares an evidence response, but the browser applies it only if its request is still current. An in-place tracker update also requires the same mounted evidence signature; otherwise a change in navigator data is sent as a complete result. Display request numbers are separate from the approved calculation revision.

`LinkRatioTriangle` is a page block with a narrow editing lifecycle, separate from `Calculation`. It keeps the draft in browser memory. Without extra controls it calls `fit(drops)`. With `LinkRatioControls` it calls `fit(draft)` for exclusions, tail controls and a priori edits, then applies the latest matching evidence to the fitted rows, chart and linked Results. Initial tail-fit and attachment selections are explicit controls, and `editor.state_id` exposes the current draft, method selection and last applied evidence/revision for a consumer-owned finalization callback. Absolute/relative and per-UWY CL/BF selections show precomputed alternatives and do not refit. See [Pages and building blocks](DASH_AUTHORING.md#pages-and-building-blocks) for the authoring model.

## Layout and deployment boundary

Shared CSS and renderer policies own routine UI presentation. Authoring code supplies analytical content and meaningful choices, not component IDs or callbacks. The current runtime is local and single-process with synchronous calculation. Persistent multi-worker state, authentication, job orchestration, alternate navigation shells and standalone export are separate extensions.
