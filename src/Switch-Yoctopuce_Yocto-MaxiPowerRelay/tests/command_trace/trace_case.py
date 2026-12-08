"""Switch-Yoctopuce_Yocto-MaxiPowerRelay is not traced.

It talks to the module through the Yoctopuce library (yocto_api).
"""

from case import Case

CASE = Case(not_covered="Yoctopuce library; the harness fake covers only the voltage output, not this driver's classes")
