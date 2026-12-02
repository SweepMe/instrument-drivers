"""Command trace of Switch-EXFO_MXS-9100: two points, each connecting input channel 1 or 2 to an output channel."""

from case import Case

CASE = Case(port="TCPIP0::192.168.0.10::inst0::INSTR", values=["1 11", "2 12"])
