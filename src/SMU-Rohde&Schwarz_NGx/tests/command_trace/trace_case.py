"""Command trace of SMU-Rohde&Schwarz_NGx: an NGM202 (two outputs, no NPLC) on a raw socket."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.10::5025::SOCKET",
    values=[1.0, 2.0],
    idn="Rohde&Schwarz,NGM202,3638.4472k03/101234,02.034",
    answers=[(r"READ\?", "1.000,0.0010")],
)
