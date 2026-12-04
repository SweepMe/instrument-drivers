"""Command trace of Switch-Keysight_819xxA: wavelength sweep in nm in slot 2 at 0 dBm."""

from case import Case


def limit(command: str | bytes) -> str:
    """Answer the range queries: wavelength in m, power in dBm."""
    text = (command.decode() if isinstance(command, bytes) else command).upper()
    if ":WAV?" in text:
        return "1.49E-06" if text.endswith("MIN") else "1.64E-06"
    return "-10.0" if text.endswith("MIN") else "+10.0"


CASE = Case(
    port="GPIB0::20::INSTR",
    parameters={
        "SweepMode": "Wavelength",
        "Slot": "2",
        "Wavelength unit": "nm",
        "Wavelength": "1550",
        "Power unit": "dBm",
        "Power": "0.0",
    },
    values=[1520.0, 1530.5],
    answers=[
        (r"\? (MIN|MAX)$", limit),
        (r"SYST:ERR\?", '+0,"No error"'),
        (r"CHAN1:WAV\?$", "1.5205E-06"),
        (r"CHAN1:POW\?$", "+0.000E+00"),
        (r"POW:UNIT\?", "+0"),
    ],
)
