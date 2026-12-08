"""Command trace of Switch-G2V_sunbrick: not covered."""

from case import Case

CASE = Case(
    not_covered="The driver hands the raw serial object to the vendored g2vsunbrick library, whose trace shows the "
    "fake handle's memory address, and configure needs an existing spectrum file at a path relative to the working "
    "folder. Its library calls were compared old against new with a fake g2vsunbrick module during the "
    "modernization (the origin/main version failed in every configure).",
)
