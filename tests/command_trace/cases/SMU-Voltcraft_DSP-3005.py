"""Command trace of SMU-Voltcraft_DSP-3005 over COM: compliance, output on/off, two set values with measurements."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Voltage in V", "Compliance": "0.456"},
    values=[1.234, 5.0],
    answers=[(r"^MEAS:ALL\?", "1.23,0.10")],
)
