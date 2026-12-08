"""Command trace of SMU-Undalogic_uSMU: voltage source over USB (COM), two SweepEditor points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
CH1:MEA:VOL sets the voltage and answers 'voltage,current'.
"""

from case import Case

CASE = Case(
    port="COM3",
    values=[1.0, 2.0],
    idn="uSMU v1.0",
    answers=[(r"CH1:MEA:VOL", "1.0,0.001")],
    default="OK",
)
