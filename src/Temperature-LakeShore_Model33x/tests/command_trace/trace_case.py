"""Command trace of Temperature-LakeShore_Model33x: SweepMode Temperature in °C, output 1, sensor A, ramp 2.5."""

from case import Case

CASE = Case(
    port="GPIB0::12::INSTR",
    parameters={
        "SweepMode": "Temperature",
        "TemperatureUnit": "°C",
        "Channel": 1,
        "Sensor": "A",
        "HeaterRange": "Medium",
        "Rate": "2.5",
        "ZeroPowerAfterSweep": True,
    },
    values=[25.0, 30.0],
    answers=[
        (r"KRDG\?", "298.150"),
        (r"CRDG\?", "25.000"),
        (r"HTR\?", "45.5"),
        (r"SETP\?", "298.150"),
        (r"MOUT\?", "12.50"),
        (r"RANGE\?", "2"),
        (r"OUTMODE\?", "1,1,0"),
        (r"RAMP\?", "1,2.50"),
        (r"PID\?", "50.0,20.0,0.0"),
    ],
    idn="LSCI,MODEL336,1234567,1.0",
)
