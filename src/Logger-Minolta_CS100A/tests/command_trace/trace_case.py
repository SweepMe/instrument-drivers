"""Command trace of Logger-Minolta_CS100A over COM: two measurements, each complete at the first request."""

from case import Case

CASE = Case(
    port="COM3",
    values=[None, None],
    answers=[(r"^MES$", "OK00, 123.4, 0.3127, 0.3290")],
)
