"""Command trace of Logger-Thorlabs_PM100: power in mW at 633 nm with averaging and thermo sensor options."""

from case import Case

CASE = Case(
    port="USB0::0x1313::0x8078::P0000001::INSTR",
    parameters={
        "Mode": "Power in mW",
        "Correction wavelength in nm": "633",
        "Averages": 10,
        "Line frequency in Hz": 50,
        "Acceleration": True,
        "Time constant in s": 1.1,
    },
    answers=[
        (r"^SYST:SENS:IDN\?$", "S120C,12345,01-Jan-2024,1,18,289"),
        (r"^SENS:CORR:WAV\? MIN$", "400"),
        (r"^SENS:CORR:WAV\? MAX$", "1100"),
        (r"^MEAS:POW\?$", "1.5E-3"),
    ],
)
