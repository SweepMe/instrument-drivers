"""Command trace of Switch-PicardIndustries_USB-Filterwheel: not traced."""

from case import Case

CASE = Case(not_covered="the PiUsb DLL is called via ctypes; checked with a scratch comparison of the DLL calls")
