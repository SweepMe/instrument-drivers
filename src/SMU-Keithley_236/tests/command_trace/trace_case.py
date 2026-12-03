"""Command trace of SMU-Keithley_236: voltage source, two points (DDC commands, terminated by the port with X)."""

from case import Case

CASE = Case(
    port="GPIB0::16::INSTR",
    parameters={"Compliance": 0.001},
    values=[0.5, 1.0],
    answers=[
        (r"^U0", "236A01"),
        (r"^H0", "1.0000E-06,2.5000E+00"),
        (r"^U9", "WRS0000000000"),
    ],
)
