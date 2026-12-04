"""Command trace of SMU-LakeShore_M81: one point at 1 V with source S1 and measure module M1."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={"Channel": "S1 + M1"},
    values=[1.0],
    answers=[
        (r"SOUR\w*1:MOD\w*\?", "VS-10"),
        (r"SENS\w*1:MOD\w*\?", "CM-10"),
        (r"READ:SENS\w*1:DC\?", "1.5e-6"),
        (r"AMPL\w*:PEAK\?", "1.0"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
