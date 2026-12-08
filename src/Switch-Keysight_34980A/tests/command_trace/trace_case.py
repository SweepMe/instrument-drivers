"""Command trace of Switch-Keysight_34980A: two channel lists, closed exclusively with a backplane relay."""

from case import Case

CASE = Case(
    port="GPIB0::9::INSTR",
    parameters={"Closed backplane relays": "1911"},
    values=["1101, 1201", "1301"],
    idn="Keysight Technologies,34980A,MY1234,2.51",
)
