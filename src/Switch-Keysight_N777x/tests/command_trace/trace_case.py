"""Command trace of Switch-Keysight_N777x: list mode sweep 1500-1510 nm, power swept in mW."""

from case import Case
from responder import ieee_block


def limit(command: str | bytes) -> str:
    """Answer the range queries: wavelength in m, power in W."""
    text = (command.decode() if isinstance(command, bytes) else command).lower()
    if ":wav?" in text:
        return "1.49E-06" if text.endswith("min") else "1.64E-06"
    return "1.0E-05" if text.endswith("min") else "1.0E-02"


CASE = Case(
    port="GPIB0::24::INSTR",
    parameters={
        "Power level": "1.0",
        "Power unit": "mW",
        "SweepMode": "Power",
        "Mode": "List",
        "List Start in nm": "1500",
        "List Stop in nm": "1510",
        "List Step in nm": "5",
        "Scan speed in nm/s": "10",
    },
    values=[1.0, 2.0],
    answers=[
        (r"\? (min|max)$", limit),
        (r":LOCK\?", "+1"),
        (r"TRIGger:CONFiguration\?", "DEF"),
        (r"swe:chec\?", "0,OK"),
        (r"swe:stat\?", "+0"),
        (r"ERRor:COUNt\?", "+0"),
        (r"sour0:pow\?$", "+1.000E-03"),
        (r"read:data\? llog", ieee_block([1.500e-6, 1.505e-6, 1.510e-6], dtype="<f8")),
    ],
)
