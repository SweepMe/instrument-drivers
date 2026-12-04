"""Command trace of Scope-Rohde&Schwarz_HMO3004: channel 1 with offset 0, three points as '<time>,<voltage>' lines."""

from case import Case

CASE = Case(
    port="USB0::0x0AAD::0x0117::123456::INSTR",
    parameters={"Channel1": True, "Channel1_Offset": "0", "TriggerLevel": "0"},
    answers=[
        (r"CHAN1:DATA:HEAD\?", "-5.0E-4,5.0E-4,3,1"),
        (r"CHAN1:DATA\?", "header\r\nheader\r\n-5E-4,0.1\r\n0,0.2\r\n5E-4,0.3\r\n"),
    ],
)
