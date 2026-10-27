# Example data policy

Bundled demonstrations use deterministic synthetic data with the neutral identity **Synthetic Motor Portfolio**. Their generation is inspectable in `source/dashboard/calendar_data.py`; the UI does not infer modelling assumptions.

An optional public quarterly triangle from the CASact chainladder sample collection is used separately for loader validation. Its source URL, exact bytes and checksum must be recorded when fetched. It is not the premium/claim-level dataset used by the reference application.

Keep model calculations in ordinary Python functions. Providers should return only prepared evidence or bounded JSON-safe result summaries suitable for browser delivery. Do not place credentials, connection settings, complete model objects or unrelated datasets in browser state.

Generated dashboards, screenshots, packages and test outputs are local build products under ignored `build/`. Local environments and input/output folders are not versioned. Shared examples should remain reproducible from the documented synthetic generator or explicitly identified public fixture.
