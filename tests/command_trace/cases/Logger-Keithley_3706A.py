"""Command trace of Logger-Keithley_3706A: scan of two channels in Current DC, two readings each, range 10 A."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={
        "Mode": "Current DC",
        "Average": 2,
        "NPLC": "Fast (0.1)",
        "Range": "10",
        "Autodelay": True,
        "Line sync": False,
        "Scanning": True,
        "Channel list": "1101;1201",
        "Channel names": "a;b",
    },
    answers=[
        # the scan is complete (state 6)
        (r"print\(scan\.state\(\)\)", "6.000000000e+00"),
        (r"printbuffer", "1.0e-03,2.0e-03,3.0e-03,4.0e-03"),
    ],
)
