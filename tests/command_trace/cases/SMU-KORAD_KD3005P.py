"""Command trace of SMU-KORAD_KD3005P: current sweep with voltage compliance."""

from case import Case

CASE = Case(
    port="COM4",
    parameters={"SweepMode": "Current in A", "Compliance": "5"},
    values=[0.1, 0.25],
    idn="KORAD KD3005P V2.0",
    default="1.000",
)
