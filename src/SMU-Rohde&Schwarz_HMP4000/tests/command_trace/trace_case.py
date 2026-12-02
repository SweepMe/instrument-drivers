"""Command trace of SMU-Rohde&Schwarz_HMP4000: an HMP4040 on a raw socket (it does not support VXI-11)."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.10::5025::SOCKET",
    values=[1.0, 2.0],
    idn="ROHDE&SCHWARZ,HMP4040,123456,HW50020001/SW2.70",
)
