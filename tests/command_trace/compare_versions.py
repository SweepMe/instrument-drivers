"""Compare what two versions of drivers send, e.g. before and after a refactoring, and write a Markdown report.

Each driver with a case file is run twice with the same GUI parameters and the same instrument answers: the old
version from a git revision and the new one from the working tree (or another revision). Both runs use the case of the
new version (src/<driver>/tests/command_trace/trace_case.py), so a driver can be compared with a revision that had no
case yet. The report lists per driver how far each run got and every difference per lifecycle step. It is a review aid
and never fails: the baselines (test_command_trace.py) are the regression gate.

Run without arguments from an IDE, or e.g.:

    python compare_versions.py --old origin/main --new my-branch SMU-Keithley_2400
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from case import load_case
from runner import CACHE, case_file, case_names, trace_driver
from trace_diff import Difference, compare, format_trace

OLD_REVISION = "origin/main"
NEW_REVISION: str | None = None  # None: the working tree; or a branch or commit
DRIVERS: list[str] = []  # empty: every driver that has a case file in the new version
REPORT = CACHE / "compare_report.md"
TRACES = CACHE / "traces"


def outcome(result: dict[str, Any]) -> str:
    """Say how far a run got: 'ok', or its first error and the step it happened in."""
    errors = [(step, text) for step, kind, text in result["events"] if kind == "E"]
    if not errors:
        return "ok"
    step, text = errors[0]
    more = f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""
    return f"{step}: {text[:150]}{more}"


def compare_driver(driver: str, old_revision: str, new_revision: str | None) -> dict[str, Any]:
    """Trace the old and the new version of a driver with the new case; return both outcomes and the differences."""
    new_case = case_file(driver, new_revision)
    case = load_case(new_case)
    if case.not_covered:
        return {"driver": driver, "skipped": case.not_covered}
    try:
        old = trace_driver(driver, old_revision, case=new_case)
    except FileNotFoundError:
        old = None  # a new driver: only the new version is traced
    new = trace_driver(driver, new_revision, parameters=old["parameters"] if old else None, case=new_case)
    TRACES.mkdir(parents=True, exist_ok=True)
    (TRACES / f"{driver}.new.trace").write_text(format_trace(new), encoding="utf-8")
    if old is None:
        return {"driver": driver, "old": "does not exist", "new": outcome(new), "differences": []}
    (TRACES / f"{driver}.old.trace").write_text(format_trace(old), encoding="utf-8")
    return {
        "driver": driver,
        "old": outcome(old),
        "new": outcome(new),
        "differences": compare(old["events"], new["events"]),
    }


def cell(text: str) -> str:
    """Return text for a Markdown table cell."""
    return " ".join(text.split()).replace("|", "\\|")


def report(results: list[dict[str, Any]], old_revision: str, new_revision: str | None) -> str:
    """Write the results as Markdown: one table line per driver, then the differences of each driver."""
    lines = [
        "# Command trace: old vs new",
        "",
        f"Old: `{old_revision}`, new: `{new_revision or 'working tree'}`. Traces in `.cache/traces/`.",
        "",
        "| Driver | Old run | New run | Differences |",
        "|---|---|---|---|",
    ]
    for result in results:
        if "skipped" in result:
            lines.append(f"| {result['driver']} | not traced: {cell(result['skipped'])} | | |")
        else:
            count = len(result["differences"])
            lines.append(f"| {result['driver']} | {cell(result['old'])} | {cell(result['new'])} | {count} |")
    for result in results:
        differences: list[Difference] = result.get("differences", [])
        if differences:
            lines += ["", f"## {result['driver']}", ""]
            lines += [f"- {shorten(str(difference))}" for difference in differences]
    return "\n".join(lines) + "\n"


def shorten(text: str, limit: int = 400) -> str:
    """Cut a long difference (e.g. a list of 400 values) for the report; the trace files keep everything."""
    return text if len(text) <= limit else f"{text[:limit]} ... ({len(text) - limit} more characters)"


def main(
    drivers: list[str] | None = None,
    old_revision: str = OLD_REVISION,
    new_revision: str | None = NEW_REVISION,
    report_file: Path = REPORT,
) -> list[dict[str, Any]]:
    """Compare the drivers, print a summary line per driver and write the report."""
    results = []
    for driver in drivers or DRIVERS or case_names(new_revision):
        try:
            result = compare_driver(driver, old_revision, new_revision)
        except Exception as exc:
            result = {"driver": driver, "skipped": f"harness error: {str(exc)[:300]}"}
        results.append(result)
        summary = result.get("skipped") or (
            f"old {result['old']} | new {result['new']} | {len(result['differences'])} differences"
        )
        print(f"{driver}: {summary}")  # noqa: T201
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(report(results, old_revision, new_revision), encoding="utf-8")
    print(f"Report: {report_file}")  # noqa: T201
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("drivers", nargs="*", help="driver folders (default: every driver with a case)")
    parser.add_argument("--old", default=OLD_REVISION, help="git revision of the old version")
    parser.add_argument("--new", default=NEW_REVISION, help="git revision of the new version (default: working tree)")
    parser.add_argument("--report", type=Path, default=REPORT, help="Markdown file to write")
    args = parser.parse_args()
    main(drivers=args.drivers, old_revision=args.old, new_revision=args.new, report_file=args.report)
