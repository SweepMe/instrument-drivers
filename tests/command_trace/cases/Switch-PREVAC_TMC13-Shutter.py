"""Command trace of Switch-PREVAC_TMC13-Shutter: not traced."""

from case import Case

CASE = Case(not_covered="PREVAC V2 frames read byte by byte with port.read(n); the fake port ignores n")
