"""Command trace of SMU-Undalogic_miniSMU-MS01: voltage source over USB (COM), two SweepEditor points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
Every command is acknowledged with 'OK'; a measurement answers 'voltage,current'.
"""

from case import Case

CASE = Case(
    port="COM3",
    values=[1.0, 2.0],
    idn="Undalogic,miniSMU MS01,123456,1.0",
    answers=[
        (r"MEAS\d:VOLT:CURR\?", "1.0,0.001"),
        (r"SYST:TEMP\?", "25.0,25.0"),
    ],
    default="OK",
)
