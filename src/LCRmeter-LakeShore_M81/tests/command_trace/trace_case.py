"""Command trace of LCRmeter-LakeShore_M81: a frequency sweep point with source S1 and measure module M1."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={"Channel": "S1 + M1", "SweepMode": "Frequency in Hz", "Range": "Auto"},
    values=[1000.0],
    answers=[
        (r"SOUR\w*1:MOD\w*\?", "VS-10"),
        (r"SENS\w*1:MOD\w*\?", "CM-10"),
        (r"STIM\w*\?", "0.01"),
        (r"FETC\w*:MULT\w*\?", "1.0e-6,-2.0e-7"),
        (r"LIA:FREQ\w*\?", "1000.5"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
