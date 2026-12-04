"""Command trace of Switch-Nanotec_SMCI: reference move and absolute positions of the motor with address 3."""

from case import Case

# the controller echoes the command without '#'; queries get a value appended
VALUES = {
    "$": "161",  # ready, no position error
    "v": " SMCI-1.0",
    "Zp": "2",
    "Zd": "0",
    "Zs": "0",
    "Zu": "400",
    "Zo": "1000",
    "Z|": "config",
    "C": "150",
    ":is_referenced": "1",
    "E": "0",
}


def echo(command: str) -> str:
    """Return the echo of a command with the value of a query."""
    body = command.removeprefix("#3")
    return "3" + body + VALUES.get(body, "")


CASE = Case(
    port="COM6",
    parameters={"Channel": 3, "Minimum frequency in Hz": 300, "Maximum frequency in Hz": 1200},
    values=[100, 200],
    answers=[(r"^#3", echo)],
)
