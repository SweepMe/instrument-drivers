"""Command trace of Switch-BiophysicalTools_P2CS over COM: channel 2 set to three pressures and measured."""

from case import Case

CASE = Case(
    port="COM4",
    parameters={
        "SweepMode": "Pressure in mbar",
        "Channel": "2",
        "Pressure limit low in mbar": "-500",
        "Pressure limit high in mbar": "500",
    },
    values=[10, -25.5, 100],
    store=False,
    answers=[
        (r"^measure:pres$", "+0.002;-0.002;+0.002;-0.006; +298.78"),
        (r"^(set:pressure:limit:(lo|hi) .*|outp:pres .*|output:pressure:reset)$", "OK"),
    ],
    idn="Biophysical Tools GmbH, Germany; P2CS, S/N: 0000000; Firmware: V04.1d(cf); Hardware: V02.1c",
)
