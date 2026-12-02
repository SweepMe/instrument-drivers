"""Command trace of SMU-Keysight_E3631A."""

from case import Case

CASE = Case(port="GPIB0::5::INSTR", values=[1.0, 2.0])
