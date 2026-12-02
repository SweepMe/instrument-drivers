"""Command trace of Logger-Rigol_DM30xx: the default mode over GPIB, one point.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    # :FUNCtion? answers another function than the selected one, so the driver switches the function
    answers=[(r"FUNC\w*\?", "ACV")],
)
