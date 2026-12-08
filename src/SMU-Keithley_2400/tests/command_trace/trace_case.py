"""Command trace of SMU-Keithley_2400: voltage source over GPIB, two sweep points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="GPIB0::24::INSTR",
    parameters={"SweepMode": "Voltage in V", "Compliance": 0.001},
    values=[0.5, 1.0],
    # A firmware from 2006, so that the driver checks the SCPI protocol of the GPIB interface
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 2400,1234567,C30   Mar 17 2006 09:29:29/A02  /K/J",
    answers=[
        (r"^SYST:MEP:STAT\?$", "1"),
        # voltage, current, resistance, time stamp, status
        (r"^READ\?$", "+5.000000E-01,+1.000000E-04,+9.910000E+37,+1.000000E+00,+2.150800E+04"),
    ],
)
