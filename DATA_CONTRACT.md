# Synthetic analytical data contract

The reference fixture uses annual underwriting cohorts 2017–2026, quarterly development ages 3–120 months and a cutoff of 2026-09-30. Observation dates determine availability. Unknown future values are None; observed zero and flat increments are real observations.

All numerical anchors and histories are generated deterministically in Python. Incurred, GWP and GEP histories share the same calendar/mask. Current premium and ultimate premium are distinct; selected loss ratios use ultimate GWP. Reference curves pool only cohorts observed at each age and use explicit ultimate-weighted denominators. Absolute reference curves use the declared final-cohort ultimate scale, not the currently selected navigator row.

Raw amounts remain in EUR. Triangle scaling to EUR m changes display only. Six triangle variants, two synthetic claim groupings and the development trackers derive from the same fixture. Synthetic claim grouping uses its declared inclusive threshold; it does not establish any fitted loss model.

The reference calculation multiplies selected loss ultimates by an explicit sensitivity while observations and premiums remain fixed. Its uncertainty controls select labelled fixed demo spreads, not fitted probability coverage. The optional public quarterly sample is an independent loader-validation dataset with its own dates and measures.
