"""Command trace of Temperature-Accretech_UFseries: not traced."""

from case import Case

CASE = Case(not_covered="the prober library waits for SRQ events via port.port.enable_event, which the fake port lacks")
