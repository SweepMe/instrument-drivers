"""Command trace of Switch-Keysight_E5250A: two channel lists."""

from case import Case

CASE = Case(
    port="GPIB0::22::INSTR",
    values=["10102; 10203", "10304"],
    idn="Agilent Technologies,E5250A,0,B.01.00",
)
