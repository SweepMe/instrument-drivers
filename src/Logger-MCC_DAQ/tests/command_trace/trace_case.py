"""Logger-MCC_DAQ is not traced: it reads the DAQ through the MCC Universal Library (mcculw over cbw64.dll)."""

from case import Case

CASE = Case(not_covered="MCC Universal Library via mcculw; compared with a fake mcculw.ul instead")
