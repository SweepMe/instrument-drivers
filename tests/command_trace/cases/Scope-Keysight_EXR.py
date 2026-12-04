"""Command trace of Scope-Keysight_EXR: one acquisition of channel 1 with ASCII data."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.5::inst0::INSTR",
    answers=[
        (r":ADER\?", "1"),
        (r":WAV:PRE\?", "0,1,4,1,1.0E-3,-2.0E-3,0,1.0E-2,0,0"),
        (r":WAV:DATA\?", "0.1,0.2,0.3,0.4,"),  # Infiniium ends ASCii data with a comma
    ],
    idn="KEYSIGHT TECHNOLOGIES,EXR254A,MY00000000,10.40",
)
