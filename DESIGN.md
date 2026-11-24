# Analytical workspace design

## Composition

A restrained, dense analytical workspace: persistent light-grey navigation; `reserving-studio` in a monospaced wordmark; portfolio context directly beneath it; a quiet highlighted destination and a collapse handle at the navigation edge. Main headings are compact and left aligned. Descriptions explain the selected analysis rather than repeat application context.

Use neutral greys and white surfaces with thin boundaries. Green denotes the selected analytical series and interactive evidence, not every heading or card. Use deliberate system typography, tabular numerals and restrained weights. Do not reproduce camera glare, tint, screen moiré or perspective as theme elements.

Match the agreed composition before adding perceived improvements. Navigation order is Details, Triangle Data, Triangle Analysis, Emergence Patterns, Reserving Results, Actual vs Expected, Incurred Tracker, Premium Tracker, then the Components gallery. Put aggregate metrics on Details and keep Results focused on its filterable table. Put example forms and component illustrations on Components. Use compact, consistent gaps between page descriptions, controls and evidence rather than stacking independent margins. Functional test success does not substitute for user approval.

## Controls

Place labelled display controls in a compact wrapping strip. Dropdowns handle longer sets; `Choice(..., presentation="segmented")` uses native radio choices for short mutually exclusive alternatives. Selected options fill their entire segment with neutral charcoal; hover remains neutral, never the native blue default. Keyboard and focus behaviour must remain usable. Calculation inputs remain a separate explicit action: changing display choices does not run numerical calculations.

## Evidence

- **Cards:** TextBlock and KeyValueList share full-width rounded card framing. Their content contracts differ (paragraphs versus label/value pairs); authors need no CSS for either. Views retain this same frame around tables and charts.
- **Triangles:** use a single visible heading, thin neutral cell borders, chronological rows/columns, sticky UWY and development headings, internal horizontal scrolling, blanks for future observations and visible latest-observed cells. Scaling is a display choice with explicit units. Both reference triangles use neutral numeric cells without value shading; Triangle Analysis shows numerical link ratios, not a heatmap. Column colouring is available to other consumers as an explicit opt-in.
- **Results tables:** Dash AG Grid Community with its native Quartz theme, right-aligned tabular numbers, dense rows, quiet header surfaces, thin separators and native sorting/filtering/resizing. Columns flex across the available width while retaining minimum widths and internal scrolling on narrow screens. Do not invent numerical methods or columns for visual symmetry.
- **Trackers:** large chart beside a comparative UWY navigator. Keep the selected cohort legible; use subtle context series and clearly labelled reference/spread evidence. The navigator aligns years, actual ratios where supplied, amount magnitude badges and sufficiently large development mini-histories. Magnitude graphics supplement, never replace, exact accessible values. Missing observations remain gaps.
- **Tracker framing:** treat controls and selected-year context as one quiet panel, without a redundant block heading. Use a compact vertical legend inside the plot's lower-right region for the mapped tracker, not a deep blank gutter below the chart. Keep background cohorts faint and the selected series green and clearly identified. Custom multi-series charts may keep an external legend when that is needed for readable evidence.
- **Absolute trackers:** show cohort amounts without a scaled relative reference or spread. Navigator mini-histories use the width of their observed span, retain interior gaps and use thin non-scaling strokes.
- **Actual versus expected:** three concise metrics over one dominant chart; comparative green bars and a dark difference line. Keep the description-to-metrics gap compact. Details defines its previous-quarter expectation.
- **Interface copy:** omit routine per-view result badges. Keep revision metadata available for verification and show calculation feedback by the action that produced it. Keep fixture and calculation limitations explicit in the data/authoring documentation; presentation does not certify a fitted numerical backend.

## Responsive behaviour

Use desktop workspace rather than a narrow report column. At narrow widths, controls wrap and chart/navigator stack; wide tables scroll internally, not the whole document. Keep navigation reopening reachable, preserve keyboard focus and reserve space for Plotly toolbars, axis titles and legends. Avoid invisible chart fallback dimensions after navigation or sidebar changes.

## Verification

Check real rendered layouts at 600×1080, 1920×1080, 2560×1440 and 3840×2160 CSS viewports, plus same-page resizing and navigation collapse/reopen. Test selected-year navigation, control changes, table variants/sorting, explicit calculation, last-good retention and independent sessions. Review screenshots as well as geometry assertions. Generated evidence belongs under `build/verification/`; screenshots and test success do not substitute for the user's design approval.
