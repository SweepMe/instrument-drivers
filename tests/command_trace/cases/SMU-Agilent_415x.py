"""Command trace of SMU-Agilent_415x: CH2 sourcing voltage in spot mode, slow, averaging 2, two points."""

from itertools import cycle

from case import Case

# Spot measurement: TI then TV are triggered, then RMD? is read twice, first the current, then the voltage
_readings = cycle(["000BI+1.00000E-04", "000BV+5.00000E-01"])


def _read_measurement_data(_command: str) -> str:
    """Return the current and the voltage reading in turn."""
    return next(_readings)


CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={
        "Channel": "CH2",
        "Speed": "Slow",
        "Compliance": "1e-3",
        "Average": "2",
    },
    values=[0.5, 1.0],
    answers=[
        (r"^:SYST:ERR\?", '+0,"No error"'),
        (r"^RMD\?", _read_measurement_data),
    ],
    idn="HEWLETT-PACKARD,4156C,0,0",
)
