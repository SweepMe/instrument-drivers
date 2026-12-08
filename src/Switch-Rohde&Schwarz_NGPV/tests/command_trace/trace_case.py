"""Command trace of Switch-Rohde&Schwarz_NGPV: NGPV 20/5, high current range, output capacitor, two voltages.

The NGPV answers no queries.
"""

from case import Case

CASE = Case(
    port="GPIB0::7::INSTR",
    parameters={
        "NGPV Model": "NGPV 20/5",
        "Current Mode": "High, 0-4.99A",
        "Compliance": 1.25,
        "Output Capacitor": "Enabled",
    },
    values=[0.0, 12.345],
)
