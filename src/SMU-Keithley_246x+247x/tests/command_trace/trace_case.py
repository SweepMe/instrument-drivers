"""Command trace of SMU-Keithley_246x+247x: voltage source with averaging over GPIB, two sweep points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="GPIB0::18::INSTR",
    parameters={"SweepMode": "Voltage in V", "Compliance": 0.001, "Average": 4, "Range": "Limited 1 µA"},
    values=[0.5, 1.0],
    idn="KEITHLEY INSTRUMENTS,MODEL 2460,04412345,1.7.12b",
    answers=[
        (r"^\*LANG\?$", "TSP"),
        (r"^print\(localnode\.model\)$", "2460"),
        # empty event log
        (r"^print\(eventlog\.getcount\(\d+\)\)$", "0"),
        (r"^print\(smu\.source\.ilimit\.level\)$", "0.001"),
        # reading, source value, event code, event node, event message: tab separated
        (r"smu\.measure\.read\(\)", "1.000000E-04\t5.000000E-01\t0\t0\t"),
    ],
)
