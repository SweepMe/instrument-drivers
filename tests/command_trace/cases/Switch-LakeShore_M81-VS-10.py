"""Command trace of Switch-LakeShore_M81-VS-10: a sine amplitude sweep point on source S2 with voltage limits."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={"Channel": "S2", "SweepMode": "Amplitude in V"},
    values=[1.0],
    answers=[
        (r"SOUR\w*2:MOD\w*\?", "VS-10"),
        (r"AMPL\w*:PEAK\?", "1.0"),
        (r"AMPL\w*:RMS\?", "0.7071"),
        (r"FREQ\w*\?", "1000.0"),
        (r"OFFS\w*\?", "0.0"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
