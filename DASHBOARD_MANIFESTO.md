# Opinionated analytical dashboards

An author should be able to assemble a useful analytical workspace without designing a website each time. Prefer a small, inspectable toolkit over a universal application framework.

## Principles

- Compose dashboards from pages, analytical blocks and layout children.
- Keep numerical calculation, evidence preparation and UI machinery separate.
- Accept ordinary Python functions through explicit bindings; do not hide analytical assumptions.
- Provide good standard trackers, triangles, tables and metrics plus a custom-figure path.
- Give every accepted block predictable meaning and every enabled control an observable effect.
- Preserve missing versus zero, explicit units, denominators, references and result identity.
- Own routine frontend layout, callbacks, formatting and chart lifecycle centrally.
- Use restrained, friendly, professional presentation with readable numerical density.
- Test actual interactions, resizing, keyboard focus, legends and table geometry across desktop and narrow layouts.
- Use deterministic synthetic examples and separately identified public validation fixtures.
- Prefer existing reliable machinery and add abstraction only after repeated friction.

The primary application runtime is live Dash. Alternate themes, navigation shells, asynchronous jobs, persistent deployment state and standalone snapshots require concrete use cases and separate acceptance criteria.
