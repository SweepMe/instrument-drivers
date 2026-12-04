"""Command trace of Logger-JEVATEC_JEVAmetVCUactive over COM (RS232): unit setup, two pressure readings of channel 1.

Answers start with ACK (0x06); their last character is the checksum, which the driver drops.
"""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Channel": 1, "Unit": "mbar", "Communication": "RS232"},
    values=[None, None],
    answers=[
        (r";4;", "\x06X"),
        (r";29", "\x06 1.23E-03X"),
        (r"5;2", "\x06VCU active 1.2X"),
    ],
)
