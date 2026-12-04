"""Command trace of Switch-FTDI_FTD2xx: HEX commands to an FT245 over the ftd2xx library, the full queue read back."""

from typing import Any

from case import Case
from fake_library import FakeLibrary

RESPONSE = b"OK"


def read(number_of_bytes: int) -> bytes:
    """Return the device's answer, cut to the requested length."""
    return RESPONSE[:number_of_bytes]


def libraries() -> dict[str, Any]:
    """Fake ftd2xx: one device in the list, two bytes waiting in the receive queue after each command."""
    return {
        "ftd2xx": FakeLibrary(
            "ftd2xx",
            returns={"listDevices": [b"A1B2C3"], "getQueueStatus": len(RESPONSE), "read": read},
        ),
    }


CASE = Case(
    port="A1B2C3",
    parameters={
        "Encoding": "HEX",
        "SweepMode": "Command",
        "Start command": "0F A0",
        "End command": "00",
        "Readout length": 0,
        "Timeout in ms": 5000,
        "Baud rate": "9600",
    },
    values=["01 02", "FF"],
    libraries=libraries,
)
