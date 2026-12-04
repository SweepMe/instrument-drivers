"""Record the baseline trace of drivers: what they send now, which test_command_trace.py compares against.

Record a baseline when a case is new, or when a driver changes what it sends on purpose; review the difference of
the baseline file in git like any other change. Run without arguments from an IDE (records every driver that has a
case but no baseline yet), or e.g.:

    python record_baselines.py Logger-Rigol_DM30xx       # record (again) these drivers
    python record_baselines.py --all                     # record every driver with a case again
"""

from __future__ import annotations

import argparse
from pathlib import Path

from case import case_names, load_case
from runner import trace_driver
from trace_diff import format_trace

HERE = Path(__file__).resolve().parent
BASELINES = HERE / "baselines"

DRIVERS: list[str] = []  # empty: every driver that has a case but no baseline yet
REVISION: str | None = None  # None: the working tree; or a branch or commit


def baseline_file(driver: str) -> Path:
    """Return the baseline file of a driver."""
    return BASELINES / f"{driver}.trace"


def record(driver: str, revision: str | None = REVISION) -> str:
    """Trace a driver and write its baseline; return the outcome."""
    case = load_case(driver)
    if case.not_covered:
        return f"not traced: {case.not_covered}"
    result = trace_driver(driver, revision)
    BASELINES.mkdir(exist_ok=True)
    baseline_file(driver).write_text(format_trace(result), encoding="utf-8", newline="\n")
    errors = [f"{step}: {text}" for step, kind, text in result["events"] if kind == "E"]
    return f"recorded with error {errors[0][:200]}" if errors else "recorded"


def main(drivers: list[str] | None = None, revision: str | None = REVISION, *, everything: bool = False) -> None:
    """Record the baselines of the drivers."""
    if not drivers:
        drivers = DRIVERS or [d for d in case_names() if everything or not baseline_file(d).exists()]
    for driver in drivers:
        print(f"{driver}: {record(driver, revision)}")  # noqa: T201


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drivers", nargs="*", help="driver folders")
    parser.add_argument("--all", action="store_true", help="record every driver with a case again")
    parser.add_argument("--revision", default=REVISION, help="git revision of the drivers (default: working tree)")
    args = parser.parse_args()
    main(drivers=args.drivers, revision=args.revision, everything=args.all)
