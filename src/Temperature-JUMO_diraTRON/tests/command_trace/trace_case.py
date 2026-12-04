"""Command trace of Temperature-JUMO_diraTRON: Modbus RTU, SweepMode Temperature in °C on device address 3.

The simulated controller echoes function 0x06, answers 0x10 with the first six bytes of the request and 0x03 with
eight registers (four floats in swapped word order: temperature, setpoint, deviation, output), each with a CRC.
In pysweepme, origin/main's read_raw(32) after a setpoint write raises on the 8-byte reply; the fake port
returns the whole reply, so both versions trace alike here.
"""

import struct

from case import Case

PROCESS_VALUES = (25.5, 100.0, -74.5, 42.0)
"""Temperature, setpoint and deviation in °C and output level in %, as read by function 0x03."""

WRITE_SINGLE_REGISTER = 0x06
WRITE_MULTIPLE_REGISTERS = 0x10


def crc16(data: bytes) -> bytes:
    """Return the Modbus RTU CRC, low byte first."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, (crc >> 8) & 0xFF])


def swapped_float(value: float) -> bytes:
    """Return a float as the diraTRON sends it: low word first."""
    packed = struct.pack(">f", value)
    return packed[2:4] + packed[0:2]


def diratron(command: str) -> bytes:
    """Return the reply frame to a Modbus request (the command arrives decoded as latin-1)."""
    request = command.encode("latin-1")
    address, function = request[0], request[1]
    if function == WRITE_SINGLE_REGISTER:
        return request
    if function == WRITE_MULTIPLE_REGISTERS:
        return request[:6] + crc16(request[:6])
    frame = bytes([address, 0x03, 16]) + b"".join(swapped_float(value) for value in PROCESS_VALUES)
    return frame + crc16(frame)


CASE = Case(
    port="COM7",
    parameters={"SweepMode": "Temperature in °C", "Channel": 3},
    values=[100.0],
    answers=[(r"(?s)^", diratron)],
)
