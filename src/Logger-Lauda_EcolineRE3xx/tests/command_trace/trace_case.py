"""Command trace of Logger-Lauda_EcolineRE3xx over COM: pump, cooling and temperature setpoints, two readings."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Pump power": "3", "Operating mode": "On 50%", "Temperature": "5.5"},
    values=[None, None],
    answers=[
        (r"^OUT SP", "OK"),
        (r"^IN PV 00$", "005.48"),
        (r"^STAT$", "0000000"),
    ],
)
