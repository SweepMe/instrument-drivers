"""Command trace of Switch-Zaber_Motion: zaber_motion calls of two positions in mm, homing needed (flag WR) at start."""

from types import SimpleNamespace
from typing import Any

from case import Case
from fake_library import FakeLibrary

# The device database folder in DataDevices exists after the first run; the fake Library downloads nothing.


def libraries() -> dict[str, Any]:
    """Fake zaber_motion: one two-axis device at address 1 that needs homing and is never busy."""
    return {
        "zaber_motion": FakeLibrary("zaber_motion"),
        "zaber_motion.ascii": FakeLibrary(
            "zaber_motion.ascii",
            returns={
                "detect_devices": [SimpleNamespace(device_address=1)],
                "axis_count": 2,
                "get_flags": {"WR"},
                "is_busy": False,
                "get_position": 12.5,
            },
            reads=("axis_count",),
        ),
    }


CASE = Case(
    port="COM3",
    parameters={"Channel": 1, "Axis": 1, "Unit": "mm", "Reach position": True, "Go home after run": True},
    values=[12.5, 3.25],
    libraries=libraries,
)
