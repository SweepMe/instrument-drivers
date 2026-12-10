"""Command trace of Switch-Keysight_N773xA: a 1x4 switch in slot 1, routed to port 2 and then port 4."""

from case import Case

CASE = Case(
    port="GPIB0::20::INSTR",
    parameters={"SweepMode": "Output port", "Slot": "1"},
    values=[2, 4],
    idn="Keysight Technologies,N7731A,MY00000000,1.0",
    answers=[
        (r"^:ROUTe1:CONFig\?$", "A,A;1,4"),
    ],
)
