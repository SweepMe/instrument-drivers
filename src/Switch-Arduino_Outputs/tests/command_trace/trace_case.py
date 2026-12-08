"""Switch-Arduino_Outputs is not traced.

It talks to the board through pyFirmata (binary Firmata protocol with a reader thread).
"""

from case import Case

CASE = Case(not_covered="pyFirmata with its own Firmata framing and reader thread; no fake for it in the harness")
