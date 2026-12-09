"""Command trace of LockIn-LakeShore_M81-VM-10: one settled lock-in point on channel M2 with analog filters.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    parameters={
        "Channel": "M2",
        "Sensitivity": "100 mV",
        "Coupling": "AC",
        "Reserve": "Highest reserve",
        "HighPassFilter": "10 Hz, 12 dB/oct",
        "LowPassFilter": "10 kHz, 6 dB/oct",
        "Averaging reference cycles": 10,
        "Reference phase shift in degrees": "As is",
        "Resistance source": "S1",
    },
    values=[1.0],
    answers=[
        (r"SENS\w*2:MOD\w*\?", "VM-10"),
        (r"SENS\w*2:LIA:DPH\w*\?", "12.5"),
        # X, Y, magnitude, phase, frequency, settling flag
        (r"FETC\w*:MULT\w*\?", "1.0e-3,2.0e-4,1.02e-3,11.3,1000.0,0"),
        (r"FETC\w*:SENS\w*2:LIA:DC\?", "3e-6"),
        (r"CALC\w*:SENS\w*2:RES\w*:\w+\?", "9.91e37"),
    ],
    idn="LSCI,M81-SSM,0,1.0",
)
