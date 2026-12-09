"""Command trace of Switch-NewEra_NE50x: two flow rates in ul/min on pump address 0, basic mode."""

from case import Case

STX = "\x02"

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Flow rate", "Rate unit": "ul/min", "Syringe diameter in mm": "8.585"},
    values=[2.5, 10.0],
    store=False,
    answers=[
        (r"ADR$", f"{STX}00S"),
        (r"VER$", f"{STX}00SNE500V3.934"),
        (r"RAT$", f"{STX}00I2.500UM"),
    ],
    default=f"{STX}00S",
)
