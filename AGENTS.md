# Workspace contract

This is a standalone analytical dashboard toolkit.

- **Using the toolkit in another project:** Start with the [integration guide](docs/integration.md). Check the consumer's installed version, then use the linked examples and [public API reference](docs/api.md). Do not read through toolkit internals unless you need to resolve a version mismatch or a behavior the docs do not cover.
- **Maintaining this repository:** Start with the [contributor guide](docs/contributing.md) for setup, source locations and verification. Read [README.md](README.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DATA_POLICY.md](DATA_POLICY.md) and the relevant source/tests before editing.

Use `reserving-studio` as the product brand. Demonstration portfolio identities remain neutral and synthetic.

Use neutral, deterministic synthetic examples and clearly identified public validation fixtures. Do not derive names, data or configuration from the user's profile or external application context. Keep application-specific numerical backends outside this toolkit; connect ordinary functions through explicit provider bindings.

Preserve missing versus zero, explicit units/denominators, calculation-versus-display separation and per-session result isolation. Use small tested analytical components instead of page-specific callbacks, HTML or CSS. Run relevant unit and real-browser tests; generated evidence belongs in build/. Do not publish services or push Git changes without authorization.
