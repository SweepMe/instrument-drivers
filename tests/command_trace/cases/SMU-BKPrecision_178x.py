"""Command trace of SMU-BKPrecision_178x over COM, 26-byte binary frames: voltage mode, two set values.

Set commands are answered with a status frame (0x12, 0x80 = command successful); 0x26 returns the readings.
"""

import struct

from case import Case


def frame(body: bytes) -> bytes:
    """Return a 26-byte frame: 0xAA, address 0, the body, zeros and the checksum of the first 25 bytes."""
    data = (b"\xaa\x00" + body).ljust(25, b"\x00")
    return data + bytes([sum(data) & 0xFF])


STATUS_OK = frame(b"\x12\x80")
# current 56 mA, voltage 1.234 V, state byte, set current 0.5 A, max voltage 60 V, set voltage 1.5 V
READINGS = frame(b"\x26" + struct.pack("<HIBHII", 56, 1234, 0, 500, 60000, 1500))
IDENTIFICATION = frame(b"\x31" + b"1785" + b"\x00\x00" + b"\x23\x01" + b"SN0012345")


def answer(command: str) -> bytes:
    """Answer a frame by its command byte."""
    code = ord(command[2]) if len(command) > 2 else 0  # noqa: PLR2004 - position of the command byte
    if code == 0x26:  # noqa: PLR2004 - read readings
        return READINGS
    if code == 0x31:  # noqa: PLR2004 - read identification
        return IDENTIFICATION
    return STATUS_OK


CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Voltage in V", "Compliance": 0.5},
    values=[1.5, 2.25],
    answers=[(r"^\xaa", answer)],
)
