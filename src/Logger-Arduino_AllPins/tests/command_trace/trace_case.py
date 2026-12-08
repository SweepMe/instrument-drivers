"""Command trace of Logger-Arduino_AllPins: digital pins 2 and 3, analog pins 0 and 1 in V."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={
        "Digital channels": "2, D3",
        "Analog channels": "A0,1",
        "Analog unit": "Volt",
        "Resolution in Bit": 10,
    },
    answers=[(r"^R", "1,0,512,1023,")],
    default="Arduino AllPins In",
)
