"""Command trace of SMU-Keysight_E3632A: voltage sweep in the 30 V range with averaging."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={
        "SweepMode": "Voltage in V",
        "RouteOut": "Front",
        "Compliance": "0.5",
        "RangeVoltage": "30 V / 4 A",
        "Average": "2",
    },
    values=[1.0, 20.0],
    answers=[
        (r"MEAS:VOLT\?", "+1.00000000E+00"),
        (r"MEAS:CURR\?", "+1.00000000E-03"),
    ],
)
