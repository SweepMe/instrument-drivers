"""Command trace of Logger-Arduino_DS18x20: two sensors in K, 10 bit, waiting for the conversion."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={
        "Unit": "K",
        "Connected sensors": 2,
        "Resolution in bit": 10,
        "Variable names": "inlet, outlet",
        "Wait for conversion": True,
    },
    answers=[
        (r"Sensors\?", "2"),
        (r"Resolution=(\d+)", "10"),
        (r"WaitForConversion=", "1"),
        (r"ReadC\?", "21.50,22.25"),
    ],
    default="Arduino DS18x20 started",
)
