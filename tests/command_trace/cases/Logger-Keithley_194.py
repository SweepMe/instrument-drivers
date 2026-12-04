"""Command trace of Logger-Keithley_194: channel 2, true RMS, AC coupling, single trigger on the positive slope."""

from case import Case

CASE = Case(
    port="GPIB0::7::INSTR",
    parameters={
        "Function Mode": "True RMS",
        "Channel": "Channel 2",
        "Sampling Rate in S/s": "5E+04",
        "Sampling Time in s": "2E-03",
        "Range": "3.2 V",
        "Trigger": "Single (pos. slope)",
        "Trigger Level (V)": "0.5",
        "Filter": "50kHz",
        "Coupling": "AC",
        "Delay in s": "0.001",
    },
    default="1.23450E-01",
)
