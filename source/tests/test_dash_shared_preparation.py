"""The engine change must reuse, not silently redefine, analytical preparation."""

import os
import subprocess
import sys


def test_shared_preparation_imports_without_panel():
    script = """
import sys
from dashboard.calendar_data import prepare_calendar_data
from dashboard.calendar_views import prepare_tracker, prepare_triangle_tables, prepare_analysis
x = prepare_calendar_data()
assert x.data_cutoff == '2026-09-30'
assert tuple(map(sum, x.observed_mask)) == (39,35,31,27,23,19,15,11,7,3)
assert len(prepare_triangle_tables(x)) == 6
assert len(prepare_tracker(x).figure_states) == 6
assert len(prepare_analysis(x)) == 2
assert 'panel' not in sys.modules
assert 'panel_dashboard' not in sys.modules
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
