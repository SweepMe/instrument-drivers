"""Regression test: every driver with a case and a baseline still sends what its baseline recorded.

The comparison ignores what does not change the behaviour (SCPI long or short form, number notation, whitespace,
messages to the user; see trace_diff.py). A failure lists the differences per lifecycle step. If the change is
intended, record the baseline again with record_baselines.py and commit it with the driver change.

The drivers, their cases (src/<driver>/tests/command_trace/trace_case.py) and their baselines (trace_baseline.trace
beside the case) come from the working tree. To test another branch or commit without checking it out, set the
environment variable COMMAND_TRACE_REVISION: drivers, cases and baselines then all come from that revision.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from case import load_case
from runner import baseline_file, case_file, case_names, trace_driver
from trace_diff import compare, parse_trace

REVISION = os.environ.get("COMMAND_TRACE_REVISION") or None


@pytest.mark.parametrize("driver", case_names(REVISION))
def test_trace_matches_baseline(driver: str) -> None:
    """The driver sends what its baseline recorded."""
    case = load_case(case_file(driver, REVISION))
    if case.not_covered:
        pytest.skip(case.not_covered)
    baseline = baseline_file(driver, REVISION)
    if not baseline.exists():
        pytest.skip("no baseline yet: run record_baselines.py")
    result = trace_driver(driver, REVISION)
    differences = compare(parse_trace(baseline.read_text(encoding="utf-8")), result["events"])
    assert not differences, "\n".join(["Differences to the baseline:", *map(str, differences)])


if __name__ == "__main__":
    raise SystemExit(pytest.main([str(Path(__file__)), "-q"]))
