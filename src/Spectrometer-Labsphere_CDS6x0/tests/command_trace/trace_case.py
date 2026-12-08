"""Command trace of Spectrometer-Labsphere_CDS6x0: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver uses the Labsphere .NET library through pythonnet (clr), which the trace cannot replace; "
    "its library calls were compared old against new with fake clr and Labsphere modules during the modernization.",
)
