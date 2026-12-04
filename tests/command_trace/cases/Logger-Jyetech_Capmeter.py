"""Logger-Jyetech_Capmeter is not traced: it reads frames the meter sends unasked (polling in_waiting())."""

from case import Case

CASE = Case(not_covered="receive-only stream: the meter sends frames unasked, the fake port only answers writes")
