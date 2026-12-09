"""Command trace of Robot-Thorlabs_NanoTrak: Kinesis .NET faked, benchtop NanoTrak, go home at start, one point.

The driver talks to the NanoTrak through the Thorlabs Kinesis .NET libraries via pythonnet, not through a SweepMe!
port. The case replaces `clr` and the Kinesis namespaces by recording fakes: the device connects at the first attempt
and reports a fixed circle position and reading. The tracer sets no `sweepvalues`, so the point keeps both axes and
only tracks and latches.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from case import Case
from fake_library import FakeLibrary

SERIAL_NUMBER = "22000001"  # prefix 22: benchtop NanoTrak


def kinesis() -> dict[str, Any]:
    """Pythonnet and Kinesis with one benchtop NanoTrak."""
    state = {"connected": False}

    def connect(_serial_number: str) -> None:
        state["connected"] = True

    library = FakeLibrary(
        "Thorlabs.MotionControl",
        reads=("IsConnected",),
        returns={
            "GetDeviceList": [SERIAL_NUMBER],
            "IsConnected": lambda _path: state["connected"],
            "Connect": connect,
            "IsSettingsInitialized": True,
            "GetCirclePosition": SimpleNamespace(HPosition=5.0, VPosition=5.0),
            "GetReading": SimpleNamespace(AbsoluteReading=0.25),
        },
    )
    return {
        "clr": FakeLibrary("clr"),
        "Thorlabs.MotionControl": library,
        "Thorlabs.MotionControl.Benchtop.NanoTrakCLI": library,
    }


CASE = Case(
    port=SERIAL_NUMBER,
    parameters={
        "Channel": "1,2",
        "GoHomeStart": True,
        "Home position": "5.0,5.0",
        "Mode": "Latch after Tracking",
        "Tracking time in s": "0.2",
    },
    values=[0],
    libraries=kinesis,
)
