"""Command trace of Scope-Rigol_DHOseries: single acquisition, 14 bit, time scale in s/div, all four channels."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.20::inst0::INSTR",
    parameters={
        "TriggerSource": "EXT",
        "TriggerCoupling": "AC",
        "TriggerSlope": "Falling",
        "TriggerLevel": "-1.25",
        "TimeRange": "Time scale in s/div",
        "TimeRangeValue": "5e-06",
        "TimeOffsetValue": "-2e-06",
        "ADCResolution": "14bit BW limited",
        "Acquisition": "Single",
        "Channel1": True,
        "Channel2": True,
        "Channel3": True,
        "Channel4": True,
        "Channel2_Range": "200",
        "Channel4_Range": "2e-2",
        "Channel4_Offset": "-0.01",
    },
    answers=[
        (r"TRIG:STAT\?", "STOP"),
        (r"WAV:PRE\?", "0,0,4,1,1e-06,-0.0005,0,0.01,0,0"),
        (r"WAV:DATA\?", "0.1,0.2,-0.3,0.4"),
    ],
    idn="RIGOL TECHNOLOGIES,DHO1074,DHO1A000000001,00.01.02",
)
