"""Command trace of Switch-Keysight_815xxA: attenuation swept in slot 3 channel 2."""

from case import Case

CASE = Case(
    port="GPIB0::28::INSTR",
    parameters={"SweepMode": "Attenuation in dB", "Channel": "2", "Slot": "3", "Attenuation in dB": "0"},
    values=[0.0, 2.5, 10.0],
)
