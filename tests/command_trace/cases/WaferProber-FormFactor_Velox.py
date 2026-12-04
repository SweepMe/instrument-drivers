"""Command trace of WaferProber-FormFactor_Velox: one point without apply.

apply() reads the sweepvalues dict that the WaferProber module sets, which the harness does not provide yet.
"""

import re

from case import Case

COMMAND = re.compile(r"Cmd=(\d+):(\w+):")
DEFAULT = "0 0 0 0 0 0 0 0 0 0"  # numbers for every field a Velox command answers that the case does not name
VALUES = {
    "ReportSoftwareVersion": "Velox 3.4",
}


def velox(command: str) -> str:
    """Answer like the Velox message server: 'Rsp=<id>:0:<values>'; the registration gets '0:0:'."""
    match = COMMAND.search(command)
    if not match:
        return "0:0:"
    return f"Rsp={match.group(1)}:0:{VALUES.get(match.group(2), DEFAULT)}"


CASE = Case(
    port="localhost",
    values=[],
    answers=[(r".", velox)],
    terminator="\n",
)
