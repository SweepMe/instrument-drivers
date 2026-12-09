"""What one driver run of the command trace needs: port, GUI parameters, sweep values and the instrument's answers.

A traced driver has a file src/<driver>/tests/command_trace/trace_case.py that defines `CASE = Case(...)`, and its
baseline beside it in trace_baseline.trace. Both travel with the driver: a branch that changes a driver also changes
its case and baseline.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from responder import DEFAULT_IDN, Answer

CASE_FILE = Path("tests", "command_trace", "trace_case.py")  # in the driver folder
BASELINE_FILE = Path("tests", "command_trace", "trace_baseline.trace")  # in the driver folder


@dataclass
class Case:
    """The run of one driver.

    Attributes:
        port: The port resource handed to the driver, e.g. 'GPIB0::5::INSTR'. Empty for drivers without a port.
        parameters: GUI parameters set on top of the driver's defaults.
        values: Sweep values; one measurement point is run per value, with apply(). Empty: one point without apply.
            A dict value is also set as `sweepvalues`, as the WaferProber and Robot modules hand them over.
        answers: (regular expression, answer) pairs for the fake instrument, see responder.Responder.
        idn: The answer to *IDN?.
        default: The answer to any other read.
        store: Whether written SCPI values are read back by the matching query.
        terminator: Appended to text answers on connections the driver opens itself (serial.Serial, sockets), e.g.
            a line feed for a driver that reads until a line break. Not used for pysweepme ports.
        answer_queue: The instrument keeps the answers of several queries in its output queue and returns them in
            order (e.g. Stanford lock-ins: write five queries, then read five answers). Otherwise a new command drops
            an unread answer, as SCPI instruments do.
        status_byte: The answer to a serial poll (`port.port.read_stb()`), e.g. 32 for 'data available' on a Fluke
            8842A; the default 1 is 'command complete' on many instruments.
        libraries: Returns the fake modules to put into sys.modules, for drivers that use a vendor library.
        prepare: Called with the driver folder before the driver is loaded, e.g. to create a file the driver needs.
        not_covered: Why the driver is not traced; the tests skip it with this reason.
    """

    port: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    values: Sequence[Any] = ()
    answers: Sequence[tuple[str, Answer]] = ()
    idn: str = DEFAULT_IDN
    default: str | bytes = "1"
    store: bool = True
    terminator: str = ""
    answer_queue: bool = False
    status_byte: int = 1
    libraries: Callable[[], dict[str, Any]] | None = None
    prepare: Callable[[Path], None] | None = None
    not_covered: str = ""


def driver_of(case_file: Path) -> str:
    """Return the driver folder name of a case file src/<driver>/tests/command_trace/trace_case.py."""
    return case_file.parents[len(CASE_FILE.parts) - 1].name


def load_case(path: Path) -> Case:
    """Load the case from a trace_case.py file."""
    module_name = "command_trace_case_" + re.sub(r"\W", "_", driver_of(path))
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None or not path.exists():
        msg = f"No case file {path}"
        raise FileNotFoundError(msg)
    module = importlib.util.module_from_spec(spec)
    # registered first, as an import does: a dataclass in the case looks up its module while it is created
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    return module.CASE
