"""Command trace of SMU-Keysight_N6705: channel 2 of an N6762A sourcing voltage pulses, 4-wire, slow, two points."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={
        "SweepMode": "Voltage in V",
        "Channel": "2",
        "Compliance": "0.5",
        "4wire": True,
        "Speed": "Slow",
        "Range": "100 mA",
        "RangeVoltage": "5.5 V",
        "CheckPulse": True,
        "PulseOnTime": "0.01",
        "PulseOffTime": "0.1",
        "PulseOffLevel": "0.2",
    },
    values=[1.0, 2.5],
    answers=[
        (r"^SYST:CHAN:MODEL\?", "N6762A"),
        (r"^MEAS:VOLT\?", "+1.000000E+00"),
        (r"^FETCH:CURR\?", "+1.000000E-03"),
        (r"^STAT:QUES:COND\?", "2"),
    ],
    idn="Agilent Technologies,N6705B,MY00000000,D.01.09",
)
