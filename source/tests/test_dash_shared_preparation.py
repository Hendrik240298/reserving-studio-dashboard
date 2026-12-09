"""Synthetic preparation works without importing the live runtime."""

import os
import subprocess
import sys


def test_shared_preparation_imports_without_dash():
    script = """
import sys
from reserving_studio_dashboard.examples.calendar_data import prepare_calendar_data
from reserving_studio_dashboard.examples.calendar_views import prepare_triangle_tables
x = prepare_calendar_data()
assert x.data_cutoff == '2026-09-30'
assert tuple(map(sum, x.observed_mask)) == (39,35,31,27,23,19,15,11,7,3)
assert len(prepare_triangle_tables(x)) == 6
assert 'dash' not in sys.modules
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
