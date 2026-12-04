"""Command trace of Monochromator-QuantumDesign_MSH-300: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver uses LotHW64.dll through the vendored lotcontrol package and a calibration .xml file; "
    "its library calls were compared old against new with a fake lotcontrol during the modernization.",
)
