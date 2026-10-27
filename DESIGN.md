# Analytical workspace design

## Composition

A restrained, dense analytical workspace: persistent light-grey navigation; `reserving-studio` in a monospaced wordmark; portfolio context directly beneath it; a quiet highlighted destination and a collapse handle at the navigation edge. Main headings are compact and left aligned. Descriptions explain the selected analysis rather than repeat application context.

Use neutral greys and white surfaces with thin boundaries. Green denotes the selected analytical series and interactive evidence, not every heading or card. Use deliberate system typography, tabular numerals and restrained weights. Do not reproduce camera glare, tint, screen moiré or perspective as theme elements.

Match the reference composition before adding perceived improvements. Navigation order is Details, Triangle Data, Triangle Analysis, Emergence Patterns, Reserving Results, Actual vs Expected, Incurred Tracker, Premium Tracker. Results is table-first: put aggregate metrics on Details and its calculation form after the table, not above it. Functional test success and a favourable review do not authorize substituting a different composition.

## Controls

Place labelled display controls in a compact wrapping strip. Dropdowns handle longer sets; `Choice(..., presentation="segmented")` uses native radio choices for short mutually exclusive alternatives. Keyboard and focus behaviour must remain usable. Calculation inputs remain a separate explicit action: changing display choices does not run numerical calculations.

## Evidence

- **Triangles:** compact chronological rows/columns, sticky UWY and development headings, an internal horizontal scroll region, blanks for future observations, restrained negative formatting and visible latest-observed cells. Scaling is a display choice with explicit units.
- **Results tables:** right-aligned tabular numbers, dense rows, quiet header surfaces, thin separators and native sorting. Do not invent numerical methods or columns for visual symmetry.
- **Trackers:** large chart beside a comparative UWY navigator. Keep the selected cohort legible; use subtle context series and clearly labelled reference/spread evidence. The navigator aligns years, actual ratios where supplied, amount magnitude badges and sufficiently large development mini-histories. Magnitude graphics supplement, never replace, exact accessible values. Missing observations remain gaps.
- **Tracker framing:** treat controls and selected-year context as one quiet panel, without a redundant block heading. Use a compact vertical legend inside the plot's lower-right region for the mapped tracker, not a deep blank gutter below the chart. Keep background cohorts faint and the selected series green and clearly identified. Custom multi-series charts may keep an external legend when that is needed for readable evidence.
- **Actual versus expected:** three concise metrics over one dominant chart; comparative green bars and a dark difference line. The reference explicitly defines its previous-quarter carry-forward baseline. It is not a fitted expectation.

## Responsive behaviour

Use desktop workspace rather than a narrow report column. At narrow widths, controls wrap and chart/navigator stack; wide tables scroll internally, not the whole document. Keep navigation reopening reachable, preserve keyboard focus and reserve space for Plotly toolbars, axis titles and legends. Avoid invisible chart fallback dimensions after navigation or sidebar changes.

## Verification

Check real rendered layouts at 600×1080, 1920×1080, 2560×1440 and 3840×2160 CSS viewports, plus same-page resizing and navigation collapse/reopen. Test selected-year navigation, control changes, table variants/sorting, explicit calculation, last-good retention and independent sessions. Review screenshots as well as geometry assertions. Generated evidence belongs under `build/verification/`; screenshots and test success do not substitute for the user's design approval.
