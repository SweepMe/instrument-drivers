"""Command trace of SMU-Agilent_B29xx: current source on channel 2 with 4-wire sensing and slow speed."""

from case import Case

CASE = Case(
    port="USB0::0x0957::0x8C18::MY12345678::INSTR",
    parameters={
        "SweepMode": "Current in A",
        "Channel": "CH2",
        "4wire": True,
        "Speed": "Slow (10)",
        "Compliance": 5.0,
    },
    values=[1.2e-3, -0.5e-3],
    answers=[
        (r"STAT:OPER:COND\?", "+1170"),
        (r"FETC:ARR\?", "+1.000000E+00,+2.000000E-03,+1.000000E-03,+0.000000E+00,+1.000000E+00"),
        (r"MEAS\?", "+5.000000E-01,+1.234000E-04"),
    ],
    idn="Keysight Technologies,B2902A,MY12345678,3.4.2011.5100",
)
