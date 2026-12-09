"""Command trace of Switch-Thorlabs_LTS: Kinesis .NET faked, homing and two absolute positions.

The driver talks to the stage through the Thorlabs Kinesis .NET libraries via pythonnet, not through a SweepMe! port.
The case replaces `clr`, `System` and the Kinesis namespaces by recording fakes: the stage connects at the first
attempt, reports a travel range of 0 mm to 300 mm, and completes homing and moves at once through their callbacks.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from case import Case
from fake_library import FakeLibrary

SERIAL_NUMBER = "45000001"


class NetDecimal:
    """System.Decimal: keeps the number, shows it in the trace."""

    def __init__(self, value: float) -> None:
        """Keep the value."""
        self.value = float(value)

    def __repr__(self) -> str:
        """Show the object in the trace."""
        return f"Decimal({self.value:g})"

    @staticmethod
    def ToDouble(decimal: NetDecimal) -> float:  # noqa: N802 - the .NET name
        """Return the number as float."""
        return decimal.value


class NetAction:
    """System.Action[UInt64]: wraps the Python callback that Kinesis calls when a command is completed."""

    def __class_getitem__(cls, item: Any) -> type[NetAction]:  # noqa: ANN401
        """Action[UInt64] is the class itself."""
        return cls

    def __init__(self, function: Callable[[int], None]) -> None:
        """Keep the callback."""
        self.function = function

    def __call__(self, task_id: int) -> None:
        """Call the wrapped callback."""
        self.function(task_id)

    def __repr__(self) -> str:
        """Show the object in the trace."""
        return "Action[UInt64](callback)"


def kinesis() -> dict[str, Any]:
    """Pythonnet and Kinesis with one LTS stage."""
    state: dict[str, Any] = {"connected": False, "position": 50.0}

    def connect(_serial_number: str) -> None:
        state["connected"] = True

    def home(callback: NetAction) -> None:
        state["position"] = 0.0
        callback(1)

    def move_to(position: NetDecimal, callback: NetAction) -> None:
        state["position"] = position.value
        callback(2)

    motion_control = FakeLibrary(
        "Thorlabs.MotionControl",
        returns={"GetDeviceList": [SERIAL_NUMBER]},
    )
    stages = FakeLibrary(
        "Thorlabs.MotionControl.IntegratedStepperMotorsCLI",
        reads=("IsConnected", "Position", "LengthMinimum", "LengthMaximum"),
        returns={
            "IsConnected": lambda _path: state["connected"],
            "Connect": connect,
            "IsSettingsInitialized": True,
            "LengthMinimum": NetDecimal(0.0),
            "LengthMaximum": NetDecimal(300.0),
            "Position": lambda _path: NetDecimal(state["position"]),
            "Home": home,
            "MoveTo": move_to,
        },
    )
    system = FakeLibrary("System", objects={"Action": NetAction, "Decimal": NetDecimal, "UInt64": int})
    return {
        "clr": FakeLibrary("clr"),
        "System": system,
        "Thorlabs.MotionControl": motion_control,
        "Thorlabs.MotionControl.IntegratedStepperMotorsCLI": stages,
    }


CASE = Case(
    port=SERIAL_NUMBER,
    parameters={"SweepMode": "Absolute position in mm", "Velocity in mm/s": 10.0, "Home at start": True},
    values=[10.0, 20.0],
    libraries=kinesis,
)
