"""Command trace of Logger-Keithley_2182A: channel 1 voltage on the 100 mV range with a moving digital filter."""

from case import Case

CASE = Case(
    port="GPIB0::7::INSTR",
    parameters={
        "Channel": "Channel 1",
        "Mode": "Voltage",
        "Range": "100 mV",
        "NPLC": "Medium (1)",
        "Digital filter": "Moving",
        "Filter count": 20,
    },
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 2182A,1234567,C02  /A02",
    answers=[(r"^:?READ\?$", "+1.2345678E-03")],
)
