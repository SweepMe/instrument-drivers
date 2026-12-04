"""Command trace of Signal-NI_VirtualBench (pyvirtualbench faked)."""

from case import Case
from library_fakes import virtualbench

CASE = Case(port="VB8012-30A1C2D", libraries=virtualbench)
