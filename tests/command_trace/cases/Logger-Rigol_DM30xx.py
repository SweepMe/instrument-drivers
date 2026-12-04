"""Command trace of Logger-Rigol_DM30xx."""

from case import Case

# :FUNCtion? answers another function than the selected one, so the driver switches the function
CASE = Case(port="GPIB0::5::INSTR", answers=[(r"FUNC\w*\?", "ACV")])
