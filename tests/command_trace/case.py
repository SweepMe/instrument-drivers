"""What one driver run of the command trace needs: port, GUI parameters, sweep values and the instrument's answers.

Each traced driver has a file cases/<driver>.py that defines `CASE = Case(...)`.
"""

from __future__ import annotations

import importlib.util
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from responder import DEFAULT_IDN, Answer

CASES = Path(__file__).resolve().parent / "cases"


@dataclass
class Case:
    """The run of one driver.

    Attributes:
        port: The port resource handed to the driver, e.g. 'GPIB0::5::INSTR'. Empty for drivers without a port.
        parameters: GUI parameters set on top of the driver's defaults.
        values: Sweep values; one measurement point is run per value, with apply(). Empty: one point without apply.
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


def case_names() -> list[str]:
    """Return the drivers that have a case file."""
    return sorted(path.stem for path in CASES.glob("*.py"))


def load_case(driver: str) -> Case:
    """Load the case of a driver from cases/<driver>.py."""
    path = CASES / f"{driver}.py"
    spec = importlib.util.spec_from_file_location("command_trace_case_" + re.sub(r"\W", "_", driver), path)
    if spec is None or spec.loader is None:
        msg = f"No case file {path}"
        raise FileNotFoundError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CASE
