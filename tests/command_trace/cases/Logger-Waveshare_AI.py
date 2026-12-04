"""Command trace of Logger-Waveshare_AI: Modbus address 5, channels 2 and 4 in the current mode."""

from case import Case


def crc16(data: bytes) -> bytes:
    """Return the Modbus RTU CRC16 of data, low byte first."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, (crc >> 8) & 0xFF])


def read_input_register(command: str) -> bytes:
    """Answer a read of one input register with 1234 mV plus 1000 mV per register."""
    request = command.encode("latin-1")
    register = int.from_bytes(request[2:4], "big")
    body = bytes([request[0], 0x04, 0x02]) + (1000 * register + 1234).to_bytes(2, "big")
    return body + crc16(body)


CASE = Case(
    port="COM5",
    parameters={"Modbus address": 5, "Channel": "2, 4", "Mode": "Current in A"},
    answers=[(r"^\x05\x04", read_input_register)],
)
