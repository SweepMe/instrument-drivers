"""Command trace of Logger-Newport_1835C over GPIB, which never echoes: information queries, two readings."""

from case import Case

CASE = Case(
    port="GPIB0::4::INSTR",
    values=[None, None],
    idn="NewportCorp,1835-C,0,3.2",
    answers=[
        (r"^ECHO\?", "0"),
        (r"^DETMODEL\?", "818-SL"),
        (r"^DETSN\?", "1234"),
        (r"^ATTNSN\?", "5678"),
        (r"^CALDATE\?", "01/02/2020"),
        (r"^UNITS\?", "W"),
        (r"^LAMBDA\?", "633"),
        (r"^ATTN\?", "0"),
        (r"^R\?", "1.234E-06"),
    ],
)
