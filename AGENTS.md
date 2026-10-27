# Workspace contract

This is a standalone analytical dashboard toolkit. Read README.md, ARCHITECTURE.md, DATA_POLICY.md and the relevant source/tests before editing.

Use `reserving-studio` as the product brand. Demonstration portfolio identities remain neutral and synthetic.

Use neutral, deterministic synthetic examples and clearly identified public validation fixtures. Do not derive names, data or configuration from the user's profile or external application context. Keep application-specific numerical backends outside this toolkit; connect ordinary functions through explicit provider bindings.

Preserve missing versus zero, explicit units/denominators, calculation-versus-display separation and per-session result isolation. Use small tested analytical components instead of page-specific callbacks, HTML or CSS. Run relevant unit and real-browser tests; generated evidence belongs in build/. Do not publish services or push Git changes without authorization.
