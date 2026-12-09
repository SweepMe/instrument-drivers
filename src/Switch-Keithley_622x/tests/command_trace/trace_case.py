"""Command trace of Switch-Keithley_622x: Model 6221 on the 20 mA range, two current steps."""

from case import Case

CASE = Case(
    port="GPIB0::12::INSTR",
    parameters={"SweepMode": "Current in A", "Range": "20 mA", "Compliance in V": 5.0},
    values=[1e-3, 2e-3],
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 6221,1234567,D03  /700x",
    answers=[
        (r"^:OUTP:INT:TRIP\?$", "1"),
        (r"^:STAT:MEAS:COND\?$", "0"),
    ],
)
