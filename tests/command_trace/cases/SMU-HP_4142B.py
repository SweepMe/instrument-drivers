"""Command trace of SMU-HP_4142B: CH5 sourcing voltage, averaging 4, two points."""

from case import Case

CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={"Channel": "CH5", "Average": "4", "Compliance": "100e-6"},  # the SMU module hands over text
    values=[0.5, 1.0],
    answers=[
        (r"^TI\d,0", "1.0000E-04"),
        (r"^TV\d,0", "5.0000E-01"),
    ],
    idn="HEWLETT-PACKARD,4142B,0,0",
)
