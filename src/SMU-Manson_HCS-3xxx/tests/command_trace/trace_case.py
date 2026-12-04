"""Command trace of SMU-Manson_HCS-3xxx: voltage sweep in which a negative value switches the output off."""

from case import Case

CASE = Case(
    port="COM6",
    parameters={"SweepMode": "Voltage in V", "Compliance": "1.5"},
    values=[1.5, -1.0, 2.0],
    answers=[(r"^GMAX", "360200"), (r"^GOCP", "200"), (r"^GETD", "12001000")],
    default="OK",
)
