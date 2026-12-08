"""Command trace of Logger-GQ_GMC-300E: one reading of the counts per minute."""

from case import Case

CASE = Case(
    port="COM3",
    # Two bytes, most significant first: 0x012C = 300 counts per minute
    answers=[(r"^<GETCPM>>$", "\x01\x2c")],
)
