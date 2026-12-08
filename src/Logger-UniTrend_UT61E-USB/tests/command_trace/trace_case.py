"""Command trace of Logger-UniTrend_UT61E-USB: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver calls he2325u.dll through ctypes.windll, which the trace cannot replace; its DLL calls "
    "were compared old against new with a fake DLL during the modernization.",
)
