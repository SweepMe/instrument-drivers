"""Command trace of Logger-Solartron_70x1: 4-wire resistance with initialization, filter and null compensation."""

from case import Case

CASE = Case(
    port="GPIB0::16::INSTR",
    parameters={
        "Mode": "True Ohm Resistance",
        "Resolution": "6 Digits",
        "Range": "1000",
        "NPLC": "Normal (0.2s)",
        "Filter": "ON",
        "Drift Correction": "OFF",
        "Use stored NULL comp.": "ON",
        "Initialize on Start": "ON",
    },
    default="1.234567E+02",
)
