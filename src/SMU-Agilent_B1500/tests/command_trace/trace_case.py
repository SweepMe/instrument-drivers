"""Command trace of SMU-Agilent_B1500: CH3 sourcing voltage in single point mode, medium speed, averaging 4."""

from case import Case

CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={
        "Channel": "CH3",
        "Speed": "Medium",
        "Range": "10 μA limited auto",
        "Compliance": "1e-3",
        "Average": "4",
    },
    values=[0.5, 1.0],
    answers=[
        (r"^ERR\?", "0,0,0,0"),
        (r"^TI ?\d,0", "1.00000E-04"),
        (r"^TV ?\d,0", "5.00000E-01"),
    ],
)
