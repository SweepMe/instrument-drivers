"""Command trace of Scope-Keysight_InfiniiVisionX: one single acquisition of channel 1 (MSO-X 3024T)."""

from case import Case
from responder import ieee_block

POINTS = 4

CASE = Case(
    port="USB0::0x2A8D::0x1766::MY12345678::INSTR",
    answers=[
        (r":OPER\w*:COND\w*\?", "+32"),  # bit 3 cleared: the acquisition is done
        (
            r":WAV\w*:PRE\w*\?",
            f"+0,+0,+{POINTS},+1,+1.00000000E-06,-2.00000000E-06,+0,+1.00000000E-04,+1.0E-01,+0",
        ),
        (r":WAV\w*:DATA\?", ieee_block([100, -100, 10, 2570], dtype="<i2")),  # 2570 = 0x0A0A inside the block
    ],
    idn="KEYSIGHT TECHNOLOGIES,MSO-X 3024T,MY12345678,07.40.2021031200",
)
