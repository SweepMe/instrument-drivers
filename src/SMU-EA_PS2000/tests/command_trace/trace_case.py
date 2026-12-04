"""SMU-EA_PS2000 is not traced yet: ea_psu_controller speaks binary telegrams; a case needs telegram answers."""

from case import Case

CASE = Case(not_covered="no scenario yet: ea_psu_controller exchanges binary telegrams (fake COM port has in_waiting)")
