"""Switch-PC_ParallelPort is not traced: it writes the port through the inpout32 DLL (ctypes)."""

from case import Case

CASE = Case(not_covered="inpout32 DLL via ctypes; no fake")
