"""Command trace of Temperature-CreaPhys_RCU001: SweepMode Temperature in K, two setpoints, zero power after sweep.

The RCU001 answers each framed request (STX, 'A', command character, memory field, value, ETX, two checksum
characters) with a frame of the same form: a read request (command '1') with the value of the memory field, a write
request with an echo of the request.
"""

from case import Case

STX = "\x02"
ETX = "\x03"

VALUES = {"tf": "0", "of": "1", "ct": "396.6", "co": "42.5", "ft": "1234.5", "rf": "1.250", "ol": "87.50"}
"""Values of the memory fields the driver reads: sensor flags, temperature in °C, output in %, thickness, rate."""


def checksum(message: str) -> str:
    """Return the two checksum characters of the RCU001 protocol."""
    total = sum(ord(character) for character in message) % 256
    return chr(total // 16 + 0x30) + chr(total % 16 + 0x30)


def frame(body: str) -> str:
    """Return a reply frame with its checksum."""
    message = STX + "A" + body + ETX
    return message + checksum(message)


def rcu001(command: str) -> str:
    """Answer a read request with the memory field's value and a write request with its echo."""
    field = command[3:5]
    if command[2] == "1":
        return frame("1" + field + VALUES.get(field, "0"))
    return frame(command[2 : command.index(ETX)])


CASE = Case(
    port="COM5",
    parameters={"SweepMode": "Temperature", "TemperatureUnit": "K", "ZeroPowerAfterSweep": True},
    values=[400.0, 450.0],
    answers=[(r".", rcu001)],
)
