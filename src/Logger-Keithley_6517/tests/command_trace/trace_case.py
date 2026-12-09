"""Command trace of Logger-Keithley_6517: current with zero correction, averaging and the voltage source at 150 V."""

from case import Case

CASE = Case(
    port="GPIB0::27::INSTR",
    parameters={
        "Range": "2 nA",
        "Rate": "Medium",
        "Average": 5,
        "Perform zero check": True,
        "Use zero correction": True,
        "Use voltage source": True,
        "Source voltage in V": 150.0,
        "Source voltage range": "1000 V",
        "Source voltage limit in V": 200.0,
    },
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 6517B,1234567,A13/700x",
    answers=[(r"^:?READ\?$", "+1.234567E-09")],
)
