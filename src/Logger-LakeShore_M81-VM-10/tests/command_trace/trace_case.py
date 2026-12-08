"""Command trace of Logger-LakeShore_M81-VM-10: one DC point on channel M1."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={"Channel": "M1", "Range": "1 V"},
    values=[1.0],
    answers=[
        (r"SENS\w*1:MOD\w*\?", "VM-10"),
        (r"READ:SENS\w*1:DC\?", "0.123"),
        (r"RES\w*:DC\?", "9.91e37"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
