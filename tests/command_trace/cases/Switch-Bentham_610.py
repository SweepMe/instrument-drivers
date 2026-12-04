"""Command trace of Switch-Bentham_610: SCPI over the bendev HID device, current sweep, lamp off after the run."""

from typing import Any

from case import Case
from fake_library import FakeLibrary

ANSWERS = {"VOLT?": "12.5", "CURR?": "6.3", "POWER?": "78.75", "FETC:BURN?": "123.4", "*IDN?": "Bentham,PSU_610,A1,1.0"}


def query(command: str) -> str:
    """Answer the queries the driver sends to the bendev device."""
    return ANSWERS.get(command, "0")


def libraries() -> dict[str, Any]:
    """Fake bendev (its Device is the driver's port) and hid (only used to list ports)."""
    return {
        "bendev": FakeLibrary("bendev", returns={"query": query}),
        "hid": FakeLibrary("hid", returns={"enumerate": []}),
    }


CASE = Case(
    port="A1",
    parameters={
        "SweepMode": "Output current in A",
        "Output current in A": "4",
        "Turn lamp off after run": True,
        "Reset burn time": False,
    },
    values=[6.3, 10.4],
    libraries=libraries,
)
