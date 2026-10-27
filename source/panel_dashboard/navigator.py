"""Bounded native Panel selection surface for comparative UWY evidence."""

from __future__ import annotations

import math
from html import escape
from typing import ClassVar

import pandas as pd
import panel as pn
import param
from dashboard.blocks import TrackerPanel

_NAV_CSS = """
.uwy-evidence { background:#fff; color:#1f2a37; border:1px solid #e3e7ee;
 border-radius:14px; box-shadow:0 8px 24px rgb(15 23 42 / 6%);
 font-family:'Segoe UI',Arial,sans-serif; overflow:auto; max-height:680px; }
.uwy-evidence * { box-sizing:border-box; }
.uwy-head,.uwy-row { display:grid; gap:8px; grid-template-columns:minmax(38px,.5fr) minmax(80px,1.1fr) minmax(68px,.8fr) minmax(86px,1.2fr); }
.uwy-premium .uwy-head,.uwy-premium .uwy-row { grid-template-columns:minmax(38px,.5fr) minmax(68px,.8fr) minmax(86px,1.2fr) minmax(86px,1.2fr); }
.uwy-head { position:sticky; top:0; z-index:1; background:#f8fafc;
 border-bottom:2px solid #e3e7ee; padding:10px 14px; color:#617589;
 font-size:10px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; }
.uwy-row { align-items:center; width:100%; min-height:84px; padding:8px 14px 8px 11px;
 border:0; border-bottom:1px solid #edf0f4; border-left:3px solid transparent;
 background:#fff; color:inherit; cursor:pointer; text-align:left; font:inherit; }
.uwy-row:hover { background:#f4f7fb; }
.uwy-row.selected { background:#f0f7f3; border-left-color:#006b3c; }
.uwy-row:focus-visible { outline:3px solid #136f78; outline-offset:-4px; background:#e8f4f5; }
.uwy-year { font-size:12px; font-weight:700; overflow-wrap:anywhere; }
.uwy-ratio { display:flex; flex-direction:column; gap:7px; font-size:12px; font-variant-numeric:tabular-nums; }
.uwy-bar { height:7px; background:#dcebe3; border-radius:3px; overflow:hidden; }
.uwy-bar-fill { display:block; height:100%; background:#006b3c; border-radius:3px; }
.uwy-primary { display:flex; flex-direction:column; align-items:center; gap:5px; font-size:11px; font-variant-numeric:tabular-nums; }
.uwy-primary::before { content:''; width:20px; height:20px; border-radius:50%; border:2px solid #006b3c; background:rgb(0 107 60 / 18%); }
.uwy-spark { min-width:0; display:block; }
.uwy-spark svg { width:100%; height:62px; display:block; }
.uwy-spark path { fill:none; stroke:#27ae60; stroke-width:1.8; }
.uwy-spark circle { fill:#27ae60; }
.uwy-spark.secondary path { stroke:#4f7cac; }
.uwy-spark.secondary circle { fill:#4f7cac; }
.uwy-empty,.uwy-missing { color:#617589; font-size:11px; }
.uwy-empty { padding:14px; }
"""


def _finite(value):
    return value is not None and not bool(pd.isna(value)) and math.isfinite(value)


def _number(value, *, percent=False):
    if not _finite(value):
        return "Not available"
    return f"{value:.1%}" if percent else f"{value:,.0f}"


def _sparkline(values, label, *, secondary=False):
    """Fixed fractional coordinate system; every missing point starts a new path."""
    commands, dots, observed = [], [], []
    contiguous = False
    for index, value in enumerate(values):
        if not _finite(value):
            contiguous = False
            continue
        x = 6 + 138 * index / max(1, len(values) - 1)
        y = 56 - 50 * min(1, max(0, value))
        commands.append(f"{'L' if contiguous else 'M'}{x:.2f},{y:.2f}")
        dots.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2" data-value="{value}"/>')
        observed.append(f"{index + 1}: {value:.1%}")
        contiguous = True
    summary = f"{label}: " + ("; ".join(observed) if observed else "No observations")
    return (
        f'<span class="uwy-spark{" secondary" if secondary else ""}">'
        f'<svg viewBox="0 0 150 62" role="img" aria-label="{escape(summary, quote=True)}">'
        f'<title>{escape(summary)}</title><path d="{" ".join(commands)}"/>{"".join(dots)}</svg>'
        + ('<span class="uwy-missing">No observations</span>' if not observed else "")
        + "</span>"
    )


def _evidence(block, value):
    headings = ["UWY"] + (["Loss ratio"] if block.show_ratio else [])
    headings += [block.primary_label, block.first_sparkline_label]
    if not block.show_ratio:
        headings.append(block.second_sparkline_label or "Secondary development")
    rows = [
        '<div class="uwy-head">'
        + "".join(f"<span>{escape(h)}</span>" for h in headings)
        + "</div>"
    ]
    for row in block.rows:
        selected = row.uwy == value
        ratio = ""
        if block.show_ratio:
            finite = _finite(row.ratio)
            width = min(100, max(0, row.ratio * 100)) if finite else 0
            bar = (
                f'<span class="uwy-bar" aria-hidden="true"><span class="uwy-bar-fill" style="width:{width:.3f}%"></span></span>'
                if finite
                else ""
            )
            ratio = f'<span class="uwy-ratio">{bar}<span>{_number(row.ratio, percent=True)}</span></span>'
        rows.append(
            f'<button type="button" tabindex="0" class="uwy-row{" selected" if selected else ""}" '
            f'data-uwy="{escape(row.uwy, quote=True)}" aria-pressed="{str(selected).lower()}">'
            f'<span class="uwy-year">{escape(row.uwy)}</span>{ratio}'
            f'<span class="uwy-primary">{_number(row.primary_value)}</span>'
            + _sparkline(row.development, block.first_sparkline_label)
            + (
                _sparkline(
                    row.secondary_development,
                    block.second_sparkline_label or "Secondary development",
                    secondary=True,
                )
                if not block.show_ratio
                else ""
            )
            + "</button>"
        )
    if not block.rows:
        rows.append('<div class="uwy-empty">No underwriting years available</div>')
    return (
        '<div class="uwy-premium">' + "".join(rows) + "</div>"
        if not block.show_ratio
        else "".join(rows)
    )


class UWYNavigator(pn.reactive.ReactiveHTML):
    """Keep the native Select as the analytical and embedded-state authority."""

    value = param.String(default="")
    evidence = param.String(default="")
    _template = '<div id="navigator" class="uwy-evidence"></div>'

    def _init_params(self):
        # Panel strips button/SVG tags from plain String data parameters.
        # Restore ONLY internally escaped/generated markup and the exact stable
        # UWY token; never relax Panel's process-wide sanitizer.
        properties = super()._init_params()
        properties["data"].evidence = self.evidence
        properties["data"].value = self.value
        return properties

    _scripts: ClassVar[dict[str, str]] = {
        "render": """
            navigator.innerHTML = data.evidence;
            navigator.addEventListener('click', (event) => {
                const row = event.target.closest('button[data-uwy]');
                if (row && navigator.contains(row)) data.value = row.dataset.uwy;
            });
            navigator.querySelectorAll('button[data-uwy]').forEach((row) => {
                const selected = row.dataset.uwy === data.value;
                row.classList.toggle('selected', selected);
                row.setAttribute('aria-pressed', String(selected));
            });
        """,
        "value": """
            navigator.querySelectorAll('button[data-uwy]').forEach((row) => {
                const selected = row.dataset.uwy === data.value;
                row.classList.toggle('selected', selected);
                row.setAttribute('aria-pressed', String(selected));
            });
        """,
    }


def build_uwy_navigator(
    block: TrackerPanel, selector: pn.widgets.Select, *, stylesheet: str = ""
) -> pn.Viewable:
    """Build evidence rows, linking only navigator SOURCE to Select TARGET."""
    navigator = UWYNavigator(
        value=selector.value or "",
        evidence=_evidence(block, selector.value),
        stylesheets=[_NAV_CSS] + ([stylesheet] if stylesheet else []),
        sizing_mode="stretch_width",
        margin=0,
    )
    navigator.jslink(selector, value="value", bidirectional=True)
    return navigator
