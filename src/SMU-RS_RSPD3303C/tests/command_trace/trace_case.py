"""Command trace of SMU-RS_RSPD3303C: current sweep on channel 2 with voltage compliance."""

from case import Case

CASE = Case(
    port="USB0::0xF4EC::0x1430::SPD3XIDQ000000::INSTR",
    parameters={"SweepMode": "Current in A", "Channel": "CH2", "Compliance": "5"},
    values=[0.1, 0.25],
    default="1.000",
)
