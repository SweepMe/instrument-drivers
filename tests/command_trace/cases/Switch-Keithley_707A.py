"""Command trace of Switch-Keithley_707A: two crosspoint sets."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    values=["A1;C12", "B3"],
)
