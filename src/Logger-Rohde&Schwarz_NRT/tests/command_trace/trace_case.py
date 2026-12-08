"""Command trace of Logger-Rohde&Schwarz_NRT: one reading of sensor 1 with zeroing."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={"Channel": 1},
    answers=[(r"SENS\d:DATA\?", "+1.234E+01,+2.5E-02")],
)
