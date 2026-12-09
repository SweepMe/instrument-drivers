"""Command trace of Switch-Keysight_8160xx: list mode sweep 1500-1510 nm in slot 2, power swept in dBm."""

from case import Case
from responder import ieee_block


def wavelength_limit(command: str | bytes) -> str:
    """Answer the wavelength range queries in m."""
    text = command.decode() if isinstance(command, bytes) else command
    return "1.49E-06" if text.lower().endswith("min") else "1.64E-06"


def power_limit(command: str | bytes) -> str:
    """Answer the power range queries in dBm."""
    text = command.decode() if isinstance(command, bytes) else command
    return "-10" if text.upper().endswith("MIN") else "+10"


CASE = Case(
    port="GPIB0::20::INSTR",
    parameters={
        "SweepMode": "Power",
        "Slot": 2,
        "Output Path": "High Power",
        "Power unit": "dBm",
        "Power": "0.0",
        "Mode": "List",
        "List Start in nm": "1500",
        "List Stop in nm": "1510",
        "List Step in nm": "5",
        "Scan speed in nm/s": "10",
    },
    values=[1.0, 2.0],
    answers=[
        # the preset is done, and slot 2 holds a module
        (r"^\*OPC\?$", "1"),
        (r"SLOT\d:EMPT", "+0"),
        (r"wav\? m", wavelength_limit),
        (r"AMPLitude\? MIN|POW\? MAX", power_limit),
        (r"wav:swe:chec\?", "0,OK"),
        (r"sweep:state\?", "+0"),
        (r"sour\d:pow\?", "+1.000E+00"),
        (r"read:data\? llog", ieee_block([1.500e-6, 1.505e-6, 1.510e-6], dtype="<f8")),
    ],
)
