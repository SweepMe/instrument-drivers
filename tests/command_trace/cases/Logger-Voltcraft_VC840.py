"""Logger-Voltcraft_VC840 is not traced: the meter streams frames unasked, and the fake port only answers writes."""

from case import Case

CASE = Case(not_covered="receive-only stream: the meter sends display frames unasked, the driver never writes")
