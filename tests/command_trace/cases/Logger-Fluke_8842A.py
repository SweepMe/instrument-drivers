"""Command trace of Logger-Fluke_8842A: AC current, slow rate, 20 mV range, external trigger with settling delay."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={
        "Mode": "AC current",
        "Rate": "Slow",
        "Range": "20 mV, 20 Ohm",
        "Trigger": "External with settling delay",
    },
    # The empty write of measure() is skipped by the port, so the read follows the last setting command: any read
    # gets the reading with its suffix
    answers=[(r"^G8$", "FLUKE,8842A,0,V4.0")],
    default="+1.23456E-3,AAC",
    status_byte=32,  # the serial poll says 'data available' (bit 5)
)
