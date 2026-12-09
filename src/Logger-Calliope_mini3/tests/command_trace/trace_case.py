"""Command trace of Logger-Calliope_mini3: one measurement point with the answer of the SweepMe! Calliope script."""

from case import Case

CASE = Case(
    port="COM3",
    answers=[
        (r"^R$", "120,48,23,-12,40,-1012,2,-1,15.5,-30.25,41,true,false"),
    ],
)
