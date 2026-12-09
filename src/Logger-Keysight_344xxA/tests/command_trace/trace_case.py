"""Command trace of Logger-Keysight_344xxA: a 34465A sampling DC voltage with internal trigger over USB.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="USB0::0x2A8D::0x0101::MY12345678::INSTR",
    parameters={
        "Mode": "Voltage DC",
        "Sampling Mode": True,
        "Sampling Time in s": 0.001,
        "Sample Count": 5,
        "Pre-Trigger Samples": 2,
        "Range": "10 V",
        "Trigger Source": "INT",
        "Trigger Level": 0.5,
        "Trigger Slope": "NEG",
        "Display": "Off",
        "Beep": "Off",
    },
    idn="Keysight Technologies,34465A,MY12345678,A.02.14-02.40-02.14-00.49-03-01",
    answers=[
        (r"^DATA:REMove\? 5,WAIT$", "+1.0E-01,+2.0E-01,+3.0E-01,+4.0E-01,+5.0E-01"),
    ],
)
