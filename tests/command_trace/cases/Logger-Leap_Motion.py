"""Logger-Leap_Motion is not traced: it reads the sensor through the Leap .NET library, without a port."""

from case import Case

CASE = Case(not_covered="vendor library LeapCSharp.NET4.5.dll / LeapC.dll via pythonnet, no port")
