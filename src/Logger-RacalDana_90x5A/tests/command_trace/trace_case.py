"""Command trace of Logger-RacalDana_90x5A: inverted period with manual trigger level on A and auto level on B."""

from case import Case

CASE = Case(
    port="GPIB0::9::INSTR",
    parameters={
        "Mode": "Period Channel A",
        "Gate/Timer Multiplier": "1e-03 (Freq., T.I., P.)",
        "Inverting result 1/x": "On",
        "Trigger Mode Ch. A": "Ch. A, MANUAL trigger level",
        "Trigger Level Ch. A Voltage (if MANUAL)": "1.5",
        "Trigger Mode Ch. B": "Ch. B, AUTO trigger level before each measurement",
    },
    default="1.00000E+03",
)
