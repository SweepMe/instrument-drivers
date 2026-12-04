"""Command trace of Temperature-BELEKTRONIG_BTC-LAB: SweepMode Temperature in °C, two setpoints, zero power after.

The BTC answers a read command (two characters, upper case) with its binary value and acknowledges a write command
(lower case) with one zero byte.
"""

from case import Case


def i4(value: int) -> bytes:
    """Return a signed 32-bit big-endian value as the BTC sends it."""
    return value.to_bytes(4, "big", signed=True)


ANSWERS = {
    "R7": b"\x01",
    "G8": i4(-65535) + i4(52428),  # output limits -100 % and 80 %
    "U1": (120).to_bytes(2, "big", signed=True),  # rated voltage 12 V
    "N1": b"BTC-LAB V2\r",
    "N2": i4(123456),
    "N3": i4(305),
    "N5": i4(0b1011),
    "B1": b"\x03",
    "T1": i4(25500),
    "T2": i4(-12345),
    "A1": i4(13107),  # 20 %
    "S1": i4(30000),
    "S2": i4(31000),
    "P1": i4(6000),
    "P2": i4(9000),
    "I1": i4(100),
    "I2": i4(150),
    "D1": i4(0),
    "D2": i4(5),
}
"""Answers of the simulated BTC-LAB to its read commands."""


def btc(command: str) -> bytes:
    """Answer a read command with its value and acknowledge a write command with a zero byte."""
    head = command[:2]
    if head in ANSWERS:
        return ANSWERS[head]
    if head[:1].islower():
        return b"\x00"
    return b""


CASE = Case(
    port="COM8",
    parameters={"SweepMode": "Temperature", "TemperatureUnit": "°C", "ZeroPowerAfterSweep": True},
    values=[30.0, 40.0],
    answers=[(r"(?s)^", btc)],
)
