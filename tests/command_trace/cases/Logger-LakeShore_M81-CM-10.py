"""Command trace of Logger-LakeShore_M81-CM-10: one AC point on channel M2 with bias voltage and analog filter."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={
        "Channel": "M2",
        "Mode": "AC",
        "Range limit": "10 µA",
        "Analog input filter": True,
        "Filter optimization": "Highest reserve",
        "Enable bias voltage": True,
        "Bias voltage in V": 0.5,
    },
    values=[1.0],
    answers=[
        (r"SENS\w*2:MOD\w*\?", "CM-10"),
        (r"READ:SENS\w*2:RMS\?", "2e-6"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
