"""Command trace of Switch-AR_Amplifier: gain in percent, two sweep values."""

from case import Case

CASE = Case(
    port="GPIB0::1::INSTR",
    parameters={"SweepMode": "Amplification in Percent"},
    values=[25.0, 50.0],
    answers=[(r"^G\?$", "G2048")],
)
