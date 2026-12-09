"""Command trace of SMU-Keithley_6430: voltage source over RS-232 with a fixed source delay, two sweep points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="COM1",
    parameters={
        "SweepMode": "Voltage in V",
        "Compliance": "1e-6",
        "Speed": "Slow",
        "Range": "Auto",
        "Average": 1,
        "Source delay in s": "1",
    },
    values=[0.5, 1.0],
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 6430,1234567,C30   Apr 19 2016 10:09:33/B01  /H/C",
    answers=[
        # one reading stored in the buffer after each trigger
        (r"TRACe:POINts:ACTual\?$", "1"),
        # voltage, current, resistance, time stamp, status
        (r"TRACe:DATA\?$", "+5.000000E-01,+1.000000E-09,+9.910000E+37,+0.000000E+00,+2.253200E+04"),
    ],
)
