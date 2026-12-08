"""Command trace of Scope-Keithley_194: one waveform of channel 1 with 16-bit samples.

The samples are zeros, as the old driver fails on other samples with numpy 2.
"""

from case import Case

# Header (first byte: bit 6 set for 16-bit data) and four 16-bit samples
WAVEFORM = bytes([0x02, 0, 0, 0, 0, 0]) + bytes(8)

CASE = Case(
    port="GPIB0::7::INSTR",
    answers=[(r"T\d+", WAVEFORM)],
    default=WAVEFORM,
)
