"""Command trace of Temperature-FormFactor_Velox: two setpoints."""

import re

from case import Case

COMMAND = re.compile(r"Cmd=(\d+):(\w+):")
DEFAULT = "0 0 0 0 0 0 0 0 0 0"  # numbers for every field a Velox command answers that the case does not name
VALUES = {
    "ReportSoftwareVersion": "Velox 3.4",
    "GetHeaterTemp": "25.0 C",
    "GetTargetTemp": "25.0 C",
    "ReadTemperatureChuckStatus": "4 0 0 0",  # 4: at temperature
    "GetAutomationTemperatureStatus": "0 Done",
    "GetReAlignTemperatureStatus": "0 Done",
}


def velox(command: str) -> str:
    """Answer like the Velox message server: 'Rsp=<id>:0:<values>'; the registration gets '0:0:'."""
    match = COMMAND.search(command)
    if not match:
        return "0:0:"
    return f"Rsp={match.group(1)}:0:{VALUES.get(match.group(2), DEFAULT)}"


CASE = Case(
    port="localhost",
    values=[25.0, 30.0],
    answers=[(r".", velox)],
    terminator="\n",
)
