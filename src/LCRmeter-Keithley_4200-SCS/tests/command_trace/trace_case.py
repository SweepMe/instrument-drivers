"""Command trace of LCRmeter-Keithley_4200-SCS: KXCI over LAN, a DC bias sweep with speed Normal.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder. The
LPTlib server is a network client of its own (ProxyClass) and is not covered.
"""

from case import Case

CASE = Case(
    port="TCPIP0::0.0.0.0::1225::SOCKET",
    parameters={
        "SweepMode": "Voltage bias in V",
        "StepMode": "None",
        "ValueRMS": 0.03,
        "ValueBias": 0.0,
        "Frequency": 100000.0,
        "Integration": "Normal",
        "TriggerDelay": "0.1",
        "Range": "Auto",
    },
    values=[-1.0, 0.0, 1.0],
    # Over LAN, KXCI answers every command; commands without data with ACK
    default="ACK",
    store=False,
    answers=[
        (r"^:CVU:MEASZ\?$", "1.234500E+03;-5.678900E+04"),
    ],
)
