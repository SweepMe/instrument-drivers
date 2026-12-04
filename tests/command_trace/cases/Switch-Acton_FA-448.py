"""Command trace of Switch-Acton_FA-448 over GPIB: filter positions 1, 3 and 6, homing to position 4 at the end.

The driver never reads after setting a filter, so the fake cannot follow the position: ?Filter always answers 3.
"""

from case import Case

CASE = Case(
    port="GPIB0::10::INSTR",
    parameters={"SweepMode": "Position", "Filter position": "1", "Home position": "4", "Configuration": ""},
    values=[1, 3, 6],
    store=False,
    answers=[
        (r"^\?Filter$", "3  ok"),
        (r"^(\d+ Filter|FHOME)$", ""),
    ],
)
