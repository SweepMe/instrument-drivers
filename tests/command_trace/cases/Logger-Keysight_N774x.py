"""Command trace of Logger-Keysight_N774x: channel 2 in mW at 1310 nm with auto gain on."""

from case import Case

CASE = Case(
    port="GPIB0::22::INSTR",
    parameters={
        "Channel": "2",
        "Power unit": "mW",
        "Wavelength unit": "nm",
        "Operating wavelength": "1310",
        "Range": "Auto",
        "Averaging time in s": "0.05",
        "Auto gain": "On",
    },
    answers=[(r":READ\d:POW\?", "+1.234E-04")],
)
