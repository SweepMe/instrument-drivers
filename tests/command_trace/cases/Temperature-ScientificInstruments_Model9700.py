"""Command trace of Temperature-ScientificInstruments_Model9700 over GPIB: channel B, two set points, idle 4.2 K."""

from case import Case

CASE = Case(
    port="GPIB0::12::INSTR",
    parameters={
        "SweepMode": "Temperature",
        "Channel": "B",
        "ZeroPowerAfterSweep": True,
        "IdleTemperature": "4.2",
    },
    values=["295", 300.5],
    store=False,
    idn="Scientific Instruments,9700,1234,1.00",
    answers=[
        (r"^N1$", "9700"),
        (r"^N2$", "1234"),
        (r"^T([AB])\?$", lambda command: f"T{command[1]}:295.150"),
        (r"^SET\?$", "295.000"),
        (r"^HTR\?$", "12.5"),
    ],
)
