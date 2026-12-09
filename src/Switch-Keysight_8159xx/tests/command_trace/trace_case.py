"""Command trace of Switch-Keysight_8159xx: a 1x4 module in slot 2, a start route and two routes as sweep values.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder. The
route query is answered by the SCPI store with the route written last.
"""

from case import Case

CASE = Case(
    port="GPIB0::20::INSTR",
    parameters={"Slot": "2", "Channel": "1", "SweepMode": "Route", "Route": "A:1"},
    values=["A:3", "A:3"],
    idn="Agilent Technologies,8164B,DE12345678,V5.25(72637)",
    answers=[
        # left ports A to A, right ports 1 to 4
        (r"^:ROUT2:CHAN1:CONF\?$", "A,A;1,4"),
    ],
)
