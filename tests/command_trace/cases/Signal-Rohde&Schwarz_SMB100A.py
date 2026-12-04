"""Command trace of Signal-Rohde&Schwarz_SMB100A."""

from case import Case

CASE = Case(port="TCPIP0::192.168.0.10::inst0::INSTR", values=[1.0e6, 2.0e6])
