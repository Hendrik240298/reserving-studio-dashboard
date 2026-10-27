"""Public demos must use neutral, independently synthetic inputs only."""

from pathlib import Path

from dashboard.calendar_data import prepare_calendar_data
from examples.compare_static_dashboards import demo_data

ROOT = Path(__file__).parents[2]


def test_both_demo_generations_have_a_neutral_synthetic_identity():
    assert prepare_calendar_data().segment == "Synthetic Motor Portfolio"
    assert demo_data().segment == "Synthetic Motor Portfolio"


def test_distribution_contains_only_toolkit_and_example_packages():
    assert not (ROOT / "source/run_quarter.py").exists()
    assert not (ROOT / "source/models").exists()
    assert not (ROOT / "source/presentation").exists()
    assert not (ROOT / "scripts").exists()
    assert not list((ROOT / "source").rglob("*.sql"))
