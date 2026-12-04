"""Command trace of Temperature-Thorlabs_Series4000: ITC temperature sweep with idle temperature and output off."""

from case import Case

CASE = Case(
    port="USB0::0x1313::0x804A::M00000001::INSTR",
    parameters={
        "SweepMode": "Temperature",
        "TemperatureUnit": "K",
        "ReachT": False,
        "IdleTemperature": "295",
        "ZeroPowerAfterSweep": True,
    },
    values=[290, 300],
    idn="Thorlabs,ITC4001,M00000001,1.0",
    answers=[
        (r"TEMP:LIM:HIGH\?$", "320"),
        (r"TEMP:LIM:LOW\?$", "280"),
        (r"^FETC:TEMP\?$", "295.5"),
    ],
)
