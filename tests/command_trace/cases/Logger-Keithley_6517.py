"""Command trace of Logger-Keithley_6517: one current reading with the voltage source at 2 V."""

from case import Case

CASE = Case(
    port="GPIB0::27::INSTR",
    parameters={"Source voltage in V": "2", "Average": 10},
    answers=[
        (r"READ\?", "+1.234567E-12NADC,+0000123.4secs,+00042RDNG#"),
        # The old driver reads the error queue until exactly this answer
        (r"SYST:ERR\?", '0,"No Error"'),
    ],
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 6517B,1234567,A13/700x",
)
