"""Record the baseline trace of drivers: what they send now, which test_command_trace.py compares against.

Record a baseline when a case is new, or when a driver changes what it sends on purpose; review the difference of
the baseline file in git like any other change. The driver and its case come from the working tree, and the baseline
is written beside the case, to src/<driver>/tests/command_trace/trace_baseline.trace, so that it is committed with the
driver.

Run without arguments from an IDE (records every driver that has a case but no baseline yet), or e.g.:

    python record_baselines.py SMU-Keithley_2400       # record (again) these drivers
    python record_baselines.py --all                   # record every driver with a case again

A trace with an error (an `E` event) is not written, because a baseline would then pin the error; use
--allow-errors (or ALLOW_ERRORS) when the error is what the driver really does, e.g. on an unsupported setting.
"""

from __future__ import annotations

import argparse

from case import load_case
from runner import baseline_file, case_file, case_names, trace_driver
from trace_diff import format_trace

DRIVERS: list[str] = []  # empty: every driver that has a case but no baseline yet
ALLOW_ERRORS = False  # write baselines that contain errors too


def record(driver: str, *, allow_errors: bool = ALLOW_ERRORS) -> str:
    """Trace a driver of the working tree and write its baseline; return the outcome."""
    case = load_case(case_file(driver))
    if case.not_covered:
        return f"not traced: {case.not_covered}"
    result = trace_driver(driver, None)
    errors = [f"{step}: {text}" for step, kind, text in result["events"] if kind == "E"]
    if errors and not allow_errors:
        return f"NOT recorded, the trace has an error ({errors[0][:200]}); fix the case or use --allow-errors"
    baseline_file(driver).write_text(format_trace(result), encoding="utf-8", newline="\n")
    return f"recorded with error {errors[0][:200]}" if errors else "recorded"


def main(drivers: list[str] | None = None, *, everything: bool = False, allow_errors: bool = ALLOW_ERRORS) -> None:
    """Record the baselines of the drivers."""
    if not drivers:
        drivers = DRIVERS or [d for d in case_names() if everything or not baseline_file(d).exists()]
    for driver in drivers:
        print(f"{driver}: {record(driver, allow_errors=allow_errors)}")  # noqa: T201


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drivers", nargs="*", help="driver folders")
    parser.add_argument("--all", action="store_true", help="record every driver with a case again")
    parser.add_argument("--allow-errors", action="store_true", help="also write traces that contain an error")
    args = parser.parse_args()
    main(drivers=args.drivers, everything=args.all, allow_errors=args.allow_errors or ALLOW_ERRORS)
