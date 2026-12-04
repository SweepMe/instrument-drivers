"""Command trace of Switch-MBRAUN_SCU101: shutter 1 opened and closed in SweepMode State, closed at the end."""

from typing import Any

from case import Case
from fake_library import FakeLibrary

STATUS_ADDRESS = 0x0000
"""Status register of shutter 1; its control register is the next address."""

REGISTERS = {STATUS_ADDRESS: 2, STATUS_ADDRESS + 1: 0}
"""Status (2: closed) and control register of the simulated shutter 1."""


def read_register(address: int, *_args: Any, **_kwargs: Any) -> int:  # noqa: ANN401
    """Return the register; the status follows the last executed control command at once."""
    return REGISTERS.get(address, 0)


def write_register(address: int, register_value: int, *_args: Any, **_kwargs: Any) -> None:  # noqa: ANN401
    """Store the control register; with the execute bit set, the shutter reaches the commanded state."""
    REGISTERS[address] = register_value
    if address == STATUS_ADDRESS + 1 and register_value & 0x0004:
        REGISTERS[STATUS_ADDRESS] = register_value & 0x0003


def libraries() -> dict[str, Any]:
    """Fake minimalmodbus: one SCU101 on the serial port, starting with a closed shutter."""
    REGISTERS.update({STATUS_ADDRESS: 2, STATUS_ADDRESS + 1: 0})
    return {
        "minimalmodbus": FakeLibrary(
            "minimalmodbus",
            returns={"read_register": read_register, "write_register": write_register},
        ),
    }


CASE = Case(
    port="COM3",
    parameters={"SweepMode": "State", "Shutter number": "1", "State at end": "Closed"},
    values=[1, 0],
    libraries=libraries,
)
