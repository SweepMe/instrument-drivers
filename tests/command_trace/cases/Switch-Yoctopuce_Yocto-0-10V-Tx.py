"""Command trace of Switch-Yoctopuce_Yocto-0-10V-Tx (Yoctopuce library faked)."""

from case import Case
from library_fakes import yoctopuce

CASE = Case(port="TX010V01-12345", values=[1.0, 2.0], libraries=yoctopuce)
