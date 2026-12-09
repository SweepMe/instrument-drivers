"""Command trace of SMU-Ossila_X200: voltage source on SMU1 with auto range over COM, two sweep points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="COM99",
    parameters={"SweepMode": "Voltage in V", "Channel": "SMU1", "Range": "Auto", "Average": 4, "Speed": "256"},
    values=[0.5, 1.0],
    answers=[
        (r"^version$", "X200 v1.2.3"),
        (r"^smu\d get range$", "1"),
        (r"^smu\d get error$", "false"),
        # 10 mA is below 10 % of the 200 mA range, so the auto range switches once to the 20 mA range
        (r"^smu\d measure 1$", "[0.5,0.01]"),
    ],
)
