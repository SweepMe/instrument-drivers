"""Command trace of Switch-NF_CA5351: current suppression with auto range, auto filter, rear terminals, gain 1E010."""

from case import Case

CASE = Case(
    port="GPIB0::3::INSTR",
    parameters={
        "Backlight": False,
        "Terminals": "rear",
        "Zero check": True,
        "I/V Gain": "1E010",
        "Use current suppression": True,
        "Range": "auto",
        "Current in A": 1e-09,
        "Use filter": True,
        "Rise time": "auto",
    },
    values=[None],
    answers=[
        (r"\*OPC\?", "1"),
        (r"\*ESR\?", "0"),
        (r"RANGE\?", "3"),
        (r"BIAS:CURRENT\?", "+1.234E-07"),
        (r"FILTER:TIME\?", "5"),
    ],
    idn="NF Corporation,CA5351,0,1.00",
)
