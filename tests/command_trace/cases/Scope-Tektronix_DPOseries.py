"""Command trace of Scope-Tektronix_DPOseries: channel 1, a waveform of three points in ASCII."""

from case import Case

PREAMBLE = '2;16;ASC;RI;MSB;"Ch1, DC coupling";3;Y;"s";1.0E-6;0.0;0;"V";1.0E-3;0.0;0.0'

CASE = Case(
    port="TCPIP0::192.168.0.10::inst0::INSTR",
    parameters={"Channel1": True, "TriggerTimeout": "1"},
    answers=[(r"WFMO\w*\?", PREAMBLE), (r"CURV\w*\?", "10,20,30")],
)
