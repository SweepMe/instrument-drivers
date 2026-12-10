"""Command trace of LCRmeter-Keithley_590: voltage bias sweep at 100 kHz, 200 pF range, 18 readings per second."""

from case import Case

CASE = Case(
    port="GPIB0::15::INSTR",
    parameters={
        "SweepMode": "Voltage bias in V",
        "Frequency": "1e8",
        "Integration": "18 /s",
        "Range": "200pF",
        "Trigger": "One-shot, talk",
        "ValueBias": "0.0",
    },
    values=[0.5, -1.25],
    answers=[(r"^B0X", "NTPK+1.2345E-12,+2.3456E-09,+5.0000E-01")],
)
