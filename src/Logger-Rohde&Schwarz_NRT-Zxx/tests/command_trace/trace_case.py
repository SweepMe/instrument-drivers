"""Command trace of Logger-Rohde&Schwarz_NRT-Zxx: one reading of an NRT-Z14 sensor on a serial port.

The driver waits 1 s per APPL try and 10 s after ZERO, so this case takes about 11 s.
"""

from case import Case

CASE = Case(
    port="COM99",
    answers=[
        (r"^APPL", "@8E oper"),
        (r"^ID", "@6E Rohde&Schwarz NRT-Z14 V3.00 2021-12-01"),
        (r"^ZERO", "@DE pack 04"),
        (r"^RTRG", "@11 +2.1234E-01 +2.1530E+01 __avrl15500"),
    ],
    default="@5D old: 1 new: 2",
)
