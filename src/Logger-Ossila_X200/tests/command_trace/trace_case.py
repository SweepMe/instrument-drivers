"""Command trace of Logger-Ossila_X200: VSense2 with ADC 2x mode over COM, one measurement point.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="COM99",
    parameters={"Channel": "VSense2", "Speed": "1024", "ADC 2x Mode": True},
    answers=[
        (r"^version$", "X200 v1.2.3"),
        (r"^vsense\d measure 1$", "[0.123456]"),
    ],
)
