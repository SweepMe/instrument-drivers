"""Regression test: every driver with a case and a baseline still sends what its baseline recorded.

The comparison ignores what does not change the behaviour (SCPI long or short form, number notation, whitespace,
messages to the user; see trace_diff.py). A failure lists the differences per lifecycle step. If the change is
intended, record the baseline again with record_baselines.py and commit it with the driver change.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from case import case_names, load_case
from record_baselines import baseline_file
from runner import REPO, trace_driver
from trace_diff import compare, parse_trace


@pytest.mark.parametrize("driver", case_names())
def test_trace_matches_baseline(driver: str) -> None:
    """The driver of the working tree sends what its baseline recorded."""
    case = load_case(driver)
    if case.not_covered:
        pytest.skip(case.not_covered)
    if not (REPO / "src" / driver).exists():
        pytest.skip("the driver is not in this checkout")
    baseline = baseline_file(driver)
    if not baseline.exists():
        pytest.skip("no baseline yet: run record_baselines.py")
    result = trace_driver(driver, None)
    differences = compare(parse_trace(baseline.read_text(encoding="utf-8")), result["events"])
    assert not differences, "\n".join(["Differences to the baseline:", *map(str, differences)])


if __name__ == "__main__":
    pytest.main([str(Path(__file__)), "-q"])
