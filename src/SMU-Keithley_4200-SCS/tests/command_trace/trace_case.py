"""Command trace of SMU-Keithley_4200-SCS: KXCI over LAN, current source on a fixed range, a repeated sweep value.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder. The
LPTlib server is a network client of its own and is not covered.
"""

from case import Case

CASE = Case(
    port="TCPIP0::0.0.0.0::1225::SOCKET",
    parameters={
        "SweepMode": "Current in A",
        "Channel": "SMU1",
        "Speed": "Medium",
        "Compliance": 2.0,
        "Range": "Fixed 100 µA",
    },
    # The repeated value checks that DV/DI is sent again in start(), as SweepMe! skips apply() for it
    values=[1e-5, 1e-5, 2e-5],
    idn="KEITHLEY INSTRUMENTS,MODEL 4200-SCS,1234567,V1.13",
    # Over LAN, KXCI answers every command; commands without data with ACK
    default="ACK",
    store=False,
    answers=[
        (r"^\*OPT\?$", "SMU1,SMU2,CVU1"),
        (r"^TV1$", "NAV+5.000000E-01"),
        (r"^TI1$", "NAI+1.000000E-05"),
    ],
)
