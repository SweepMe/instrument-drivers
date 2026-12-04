"""Command trace of Switch-Keithley_2700: closes two channels one after the other."""

from case import Case

CASE = Case(
    port="GPIB0::16::INSTR",
    parameters={"SweepMode": "Channels", "Switch settling time in ms": 0},
    values=["101", "105"],
)
