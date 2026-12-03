"""Command trace of SMU-HP_4145: CH2 sourcing voltage at medium speed, two points."""

from case import Case

CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={"Channel": "CH2", "Speed": "Medium", "Compliance": "1e-3"},  # the SMU module hands over text
    values=[0.5, 1.0],
    answers=[
        (r"^TI\d", "NBI+1.000000E-04"),
        (r"^TV\d", "NBV+5.000000E-01"),
    ],
    idn="HEWLETT-PACKARD,4145B,0,0",
)
