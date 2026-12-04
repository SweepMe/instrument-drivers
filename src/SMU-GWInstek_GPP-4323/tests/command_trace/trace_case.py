"""Command trace of SMU-GWInstek_GPP-4323: voltage sweep on channel 2 with current compliance."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Voltage in V", "Channel": "2", "Compliance": "0.05"},
    values=[1.0, 2.5],
    answers=[(r"^MEAS\d:ALL\?", "1.000,0.010,0.010")],
)
