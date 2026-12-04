"""Command trace of Logger-Keithley_2700: scan of three channels in Voltage DC with a fixed range of 1 MOhm."""

from case import Case

CASE = Case(
    port="GPIB0::16::INSTR",
    parameters={
        "Mode": "Voltage DC",
        "Digits": "6",
        "Trigger": "Immediate",
        "Integration speed": "Medium",
        "Range": "1000000",
        "Scanning": True,
        "Channel list": "101:103",
    },
    answers=[
        # bytes available, bytes in use: 16 bytes per reading of the three channels
        (r"TRAC:FREE\?", "1000,48"),
        (r"FETC", "1.5,2.5,3.5"),
    ],
)
