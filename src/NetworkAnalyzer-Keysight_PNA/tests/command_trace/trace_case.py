"""Command trace of NetworkAnalyzer-Keysight_PNA: three frequency points, binary data transfer (REAL,64, SWAP)."""

from case import Case
from responder import ieee_block

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={"FrequencyStepPointsType": "Linear (points)", "FrequencyStepPoints": 3},
    answers=[
        (r"CALC:X\?", ieee_block([1e6, 2e6, 3e6])),
        (r"DATA\? SDATA", ieee_block([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])),
        (r"CSET:DATE\?", "2024,1,31"),
        (r"CSET:TIME\?", "12,30,0"),
    ],
)
