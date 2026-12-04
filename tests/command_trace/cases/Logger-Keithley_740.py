"""Command trace of Logger-Keithley_740: one temperature reading of channel 2."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={"Channel": "2"},
    answers=[(r"^C\d+X", "NTCK+0293.1500E+0")],
)
