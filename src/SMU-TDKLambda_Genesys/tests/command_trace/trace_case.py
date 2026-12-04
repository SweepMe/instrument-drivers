"""Command trace of SMU-TDKLambda_Genesys: voltage sweep of the power supply with address 6; the output is off once."""

from case import Case

CASE = Case(
    port="COM7",
    parameters={"SweepMode": "Voltage in V", "Channel": "6", "Compliance": "0.5"},
    values=[1.0, 2.5],
    answers=[(r"^MV\?", "1.000"), (r"^MC\?", "0.100"), (r"^OUT\?", "OFF")],
    default="OK",
)
