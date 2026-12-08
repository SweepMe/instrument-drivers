"""Command trace of Logger-Voltcraft_K204 over COM, binary frames: model number, two readings of all four inputs.

The frame reads T1 to T4 as 23.9, -5.2, 123.4 and 0.0 °C; the selected unit is K, so the conversion is traced too.
"""

from case import Case

FRAME = b"\x02\x80\x80\x00\x00\x00\x00\x00\xef\xff\xcc\x04\xd2" + b"\x00" * 31 + b"\x03"

CASE = Case(
    port="COM3",
    parameters={"Unit": "K", "Channel3": False, "Channel4 variable": "Sample"},
    values=[None, None],
    answers=[
        (r"^K$", b"K204"),
        (r"^A$", FRAME),
    ],
)
