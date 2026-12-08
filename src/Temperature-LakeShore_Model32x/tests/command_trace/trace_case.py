"""Command trace of Temperature-LakeShore_Model32x: SweepMode Temperature in K, heater High, ramp 2.5, two setpoints."""

from case import Case

CASE = Case(
    port="COM6",
    parameters={
        "SweepMode": "Temperature",
        "TemperatureUnit": "K",
        "HeaterRange": "High",
        "Rate": "2.5",
        "ZeroPowerAfterSweep": True,
    },
    values=[300.0, 310.0],
    answers=[
        (r"CDAT\?", "295.123"),
        (r"HEAT\?", "12.5"),
        (r"SETP\?", "300.000"),
        (r"MOUT\?", "5.00"),
        (r"RANG\?", "3"),
        (r"RAMPR\?", "2.50"),
        (r"RAMPS\?", "0"),
    ],
    idn="LSCI,MODEL321,0,1.0",
)
