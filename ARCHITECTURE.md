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

The browser receives bounded, finite JSON summaries in signed envelopes. Signatures provide integrity, not encryption. Views identify the approved result revision they rendered. Calculation/provider failures retain the last good evidence. Views update independently, not as a cross-page atomic transaction.

Tracker row clicks and dropdown selections set the year in the browser, without a navigation request to the server. Each View numbers its display requests in the browser. Python prepares an evidence response, but the browser applies it only if its request is still current. An in-place tracker update also requires the same mounted evidence signature; otherwise a change in navigator data is sent as a complete result. Display request numbers are separate from the approved calculation revision.

## Layout and deployment boundary

Shared CSS and renderer policies own routine UI presentation. Authoring code supplies analytical content and meaningful choices, not component IDs or callbacks. The current runtime is local and single-process with synchronous calculation. Persistent multi-worker state, authentication, job orchestration, alternate navigation shells and standalone export are separate extensions.
