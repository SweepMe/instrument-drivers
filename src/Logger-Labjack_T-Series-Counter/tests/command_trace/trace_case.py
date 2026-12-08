"""Command trace of Logger-Labjack_T-Series-Counter: one T7 on USB, the default pins, one point.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake of the LJM library
(library_fakes.labjack: a register store) and compares the library calls with trace_baseline.trace in this folder.
"""

from case import Case
from library_fakes import labjack

CASE = Case(port="T7:SN470012345", libraries=labjack)
