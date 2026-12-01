"""Command trace of Scope-Rohde&Schwarz_RTx: channel 1 with offset 0, one waveform of three points."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.10::inst0::INSTR",
    parameters={"Channel1": True, "Channel1_Offset": "0"},
    answers=[
        (r"CHAN\w*1:DATA:HEAD\w*\?", "-5.0E-4,5.0E-4,3,1"),
        (r"CHAN\w*1:DATA\?", "0.1,0.2,0.3"),
    ],
)
