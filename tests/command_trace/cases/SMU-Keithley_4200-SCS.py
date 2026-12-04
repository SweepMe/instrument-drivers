"""Command trace of SMU-Keithley_4200-SCS: KXCI over GPIB, SMU2 sourcing voltage at medium speed, two points."""

from case import Case

CASE = Case(
    port="GPIB0::17::INSTR",  # a GPIB port selects KXCI; "LPTlib via <IP>" would select the LPTlib server
    parameters={"Channel": "SMU2", "Speed": "Medium", "Range": "Limited 10 nA", "Average": "2"},
    values=[0.5, 1.0],
    answers=[
        (r"^TV\d", "NBV+5.000000E-01"),
        (r"^TI\d", "NBI+5.000000E-04"),
        (r"\*OPT\?", "SMU1,SMU2,SMU3,SMU4"),
    ],
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 4200-SCS,0,V1.0",
)
