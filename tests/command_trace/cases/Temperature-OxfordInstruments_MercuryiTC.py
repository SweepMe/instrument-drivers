"""Command trace of Temperature-OxfordInstruments_MercuryiTC: two temperature points of a K sensor and a heater."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Temperature", "TemperatureUnit": "K"},
    values=[25.0, 30.0],
    answers=[
        (r"^READ:SYS:CAT$", "STAT:SYS:CAT:DEV:MB1.T1:TEMP:DEV:MB0.H1:HTR"),
        (r"^READ:DEV:\S+:SIG:TEMP$", "STAT:DEV:MB1.T1:TEMP:SIG:TEMP:300.0000K"),
        (r"^READ:DEV:\S+:SIG:POWR$", "STAT:DEV:MB0.H1:HTR:SIG:POWR:0.0000W"),
    ],
    default="STAT:SET:DEV:MB1.T1:TEMP:VALID",
    store=False,
)
