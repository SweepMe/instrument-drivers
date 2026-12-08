"""Command trace of Switch-Optem_LampLink2ps: the lamp is switched on with a brightness and off at the end."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Mode": "Brightness", "Brightness in %": "55.5"},
    default="OK",
)
