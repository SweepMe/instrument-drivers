"""Command trace of Switch-Festo_edrive: festo-edcon calls of two positions, axis not referenced at the start."""

from typing import Any

from case import Case
from fake_library import FakeLibrary


def libraries() -> dict[str, Any]:
    """Fake the three festo-edcon modules the driver imports; the motion handler reports an unreferenced axis."""
    motion = FakeLibrary(
        "edcon.edrive.motion_handler",
        returns={
            "referenced": False,
            "target_position_reached": False,
            "position_info_string": "Position [Set, Current]: [1500, 1499]",
            "current_position": 1500,
        },
    )
    return {
        "edcon.edrive.com_modbus": FakeLibrary("edcon.edrive.com_modbus"),
        "edcon.edrive.motion_handler": motion,
        "edcon.utils.logging": FakeLibrary("edcon.utils.logging"),
    }


CASE = Case(
    port="192.168.0.1",
    parameters={"SweepMode": "Absolute position in µm", "Velocity": "5000"},
    values=[1500, 250.7],
    libraries=libraries,
)
