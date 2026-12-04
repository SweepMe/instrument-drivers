"""Logger-PCsensor_HidTEMPer is not traced: it reads the sensor through the vendor DLL HidFTDll.dll, without a port."""

from case import Case

CASE = Case(not_covered="vendor library HidFTDll.dll via ctypes, no port")
