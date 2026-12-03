"""Logger-PC_Gamepad is not traced: it reads the gamepad through XInput (ctypes DLL)."""

from case import Case

CASE = Case(not_covered="XInput DLL via ctypes; no fake")
