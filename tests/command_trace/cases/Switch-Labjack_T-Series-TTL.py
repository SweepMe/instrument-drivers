"""Command trace of Switch-Labjack_T-Series-TTL (LJM library faked)."""

from case import Case
from library_fakes import labjack

CASE = Case(port="T7:SN470012345", libraries=labjack)
