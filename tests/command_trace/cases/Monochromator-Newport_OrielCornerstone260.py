"""Command trace of Monochromator-Newport_OrielCornerstone260 over GPIB, which never echoes: setup and two wavelengths.

Filter, output port, shutter and slit widths are read back from the stored writes; WAVE? and GRAT? have fixed answers.
"""

from case import Case

CASE = Case(
    port="GPIB0::4::INSTR",
    parameters={
        "SweepMode": "Wavelength [nm]",
        "Output": "Axial",
        "Filter": "2",
        "Grating": "1",
        "SlitOutput": "1500",
        "SlitInput": "As is",
    },
    values=[450.12345, 1234.5],
    answers=[
        (r"^STB\?", "00"),
        (r"^ERROR\?", "1"),
        (r"^INFO\?", "Oriel, Model 74100 Cornerstone 260,SN123,V1.00.00"),
        (r"^WAVE\?", "450.123"),
        (r"^GRAT\?", "1,1200,BLUE"),
    ],
)
