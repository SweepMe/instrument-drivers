"""Command trace of Switch-Thorlabs_StepperMotor: Kinesis .NET faked, stepper in bay 1, two absolute positions.

The driver talks to the modular rack through the Thorlabs Kinesis .NET libraries via pythonnet, not through a SweepMe!
port. The case replaces `clr`, `System` and the Kinesis namespaces by recording fakes: the rack connects at the first
attempt, and the motor reports motion once after each move and has arrived at the next status read.
"""

from __future__ import annotations

from typing import Any

from case import Case
from fake_library import Fake, FakeLibrary

SERIAL_NUMBER = "70000001"


class NetDecimal:
    """System.Decimal: keeps the number; str() gives the number as Kinesis does."""

    def __init__(self, value: float | NetDecimal) -> None:
        """Keep the value."""
        self.value = value.value if isinstance(value, NetDecimal) else float(value)  # Decimal(Decimal) copies

    def __repr__(self) -> str:
        """Show the object in the trace."""
        return f"Decimal({self.value:g})"

    def __str__(self) -> str:
        """Return the number as text."""
        return f"{self.value:g}"


class NetAction:
    """System.Action[UInt64]: wraps the Python callback that Kinesis calls when a command is completed."""

    def __class_getitem__(cls, item: Any) -> type[NetAction]:  # noqa: ANN401
        """Action[UInt64] is the class itself."""
        return cls

    def __init__(self, function: Any) -> None:  # noqa: ANN401
        """Keep the callback."""
        self.function = function

    def __repr__(self) -> str:
        """Show the object in the trace."""
        return "Action[UInt64](callback)"


class Rack:
    """The ModularRack object: a recording fake that can also be indexed by bay, rack[1]."""

    def __init__(self, library: FakeLibrary) -> None:
        """Wrap a recording fake of the rack."""
        self._fake = Fake("ModularRack()", library)
        self._library = library

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401
        """Pass attribute reads on to the recording fake."""
        return getattr(self._fake, name)

    def __getitem__(self, bay: int) -> Fake:
        """Return the bay as a recording fake."""
        return Fake(f"ModularRack()[{bay}]", self._library)

    def __repr__(self) -> str:
        """Show the object in the trace."""
        return "ModularRack()"


def kinesis() -> dict[str, Any]:
    """Pythonnet and Kinesis with one modular rack."""
    state: dict[str, Any] = {"connected": False, "position": 0.0, "moving": False}

    def connect(_serial_number: str) -> None:
        state["connected"] = True

    def move_to(position: NetDecimal, _callback: NetAction) -> None:
        state["position"] = position.value
        state["moving"] = True

    def is_in_motion(_path: str) -> bool:
        """In motion at the first status read after a move, then arrived."""
        moving, state["moving"] = state["moving"], False
        return moving

    motion_control = FakeLibrary(
        "Thorlabs.MotionControl",
        reads=("IsConnected", "Position", "IsInMotion", "IsMoving"),
        returns={
            "GetDeviceList": [SERIAL_NUMBER],
            "IsConnected": lambda _path: state["connected"],
            "Connect": connect,
            "IsSettingsInitialized": True,
            "Position": lambda _path: NetDecimal(state["position"]),
            "IsInMotion": is_in_motion,
            "IsMoving": False,
            "MoveTo": move_to,
        },
    )
    motion_control.returns["CreateModularRack"] = lambda _type_id, _serial_number: Rack(motion_control)
    system = FakeLibrary("System", objects={"Action": NetAction, "Decimal": NetDecimal, "UInt64": int})
    return {
        "clr": FakeLibrary("clr"),
        "System": system,
        "Thorlabs.MotionControl": motion_control,
    }


CASE = Case(
    port=SERIAL_NUMBER,
    parameters={"Channel": "1", "SweepMode": "Position", "Max Velocity in mm/s": "2.0", "Home at start": True},
    values=[1.0, 2.0],
    libraries=kinesis,
)
