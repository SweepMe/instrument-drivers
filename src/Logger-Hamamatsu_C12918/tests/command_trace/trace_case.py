"""Command trace of Logger-Hamamatsu_C12918: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver calls WRange.dll through ctypes.windll, which the trace cannot replace; its DLL calls were "
    "compared old against new with a fake DLL during the modernization.",
)
