"""Command trace of Logger-HighFinesse_WS-6: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver calls wlmData.dll of the HighFinesse software through ctypes.WinDLL, which the trace "
    "cannot replace.",
)
