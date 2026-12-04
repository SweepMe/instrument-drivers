"""Command trace of Spectrometer-OceanOptics_OceanDirect: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver imports the OceanDirect SDK found through the environment variable OCEANDIRECT_HOME at "
    "module level; its SDK calls were compared old against new with a fake oceandirect module during the "
    "modernization.",
)
