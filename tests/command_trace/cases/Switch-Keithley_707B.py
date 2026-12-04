"""Command trace of Switch-Keithley_707B: two channel lists."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    values=["1101; 1201", "1301"],
    idn="Keithley Instruments,707B,0,1.0",
)
