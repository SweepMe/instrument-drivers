"""Command trace of LockIn-LakeShore_M81-CM-10: one settled lock-in point on channel M1."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={"Channel": "M1"},
    values=[1.0],
    answers=[
        (r"SENS\w*1:MOD\w*\?", "CM-10"),
        (r"FETC\w*:MULT\w*\?", "1.0e-6,2.0e-7,1.02e-6,11.3,1000.0,0"),
        (r"FETC\w*:SENS\w*1:DC\?", "3e-9"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
