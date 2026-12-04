"""Command trace of SMU-KORAD_KWR100: voltage sweep of the power supply with bus address 3."""

from case import Case

CASE = Case(
    port="COM5",
    parameters={"SweepMode": "Voltage in V", "Channel": "3", "Compliance": "0.2"},
    values=[1.0, 2.5],
    answers=[(r"^\*IDN3\?", "KORAD KWR103 V1.0")],
    default="1.000",
)
