"""Command trace of Monochromator-Bentham_TMc300: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver calls benhw64.dll through ctypes.WinDLL with a .cfg/.atr setup file, which the trace "
    "cannot replace; its DLL calls were compared old against new with a fake DLL during the modernization.",
)
