"""Command trace of Logger-Rohde&Schwarz_RTx: two measurement places with statistics over 10 waveforms."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.5::inst0::INSTR",
    parameters={
        "Number of places": 2,
        "Waveform count": 10,
        "Place 1 channel": "CH1",
        "Place 1 mode": "Frequency in Hz",
        "Place 1 statistics": "Average",
        "Place 2 channel": "CH2",
        "Place 2 mode": "Amplitude in V",
        "Place 2 statistics": "Current",
    },
    answers=[
        (r"WFMC\w*\?", "10"),
        (r"RES:ACT\?", "1.5E+03"),
        (r"RES:AVG\?", "2.5E-01"),
    ],
)
