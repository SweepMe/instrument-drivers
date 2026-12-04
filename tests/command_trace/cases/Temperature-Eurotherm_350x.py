"""Command trace of Temperature-Eurotherm_350x: Modbus RTU on channel 2, setpoint sweep to 30 °C."""

from case import Case

# Modbus register -> raw value (one decimal place: 250 is 25.0)
REGISTERS = {
    21258: 1,  # Resolution of the 350x: one decimal place
    525: 1,  # DecimalPointPosition: nnn.n
    1 + 1024: 250,  # ProcessValue2
    2 + 1024: 300,  # SetPoint2
    3 + 1024: 100,  # ManualOutput2
    30 + 1024: 1000,  # OutputHigh2
    31 + 1024: 0,  # OutputLow2
    273 + 1024: 0,  # ManualMode2
    35 + 1024: 100,  # SetPointRampRate2, two decimal places
    8194: 1,  # RampUnit: per minute
}


def crc16(frame: bytes) -> bytes:
    """Return the Modbus RTU CRC of a frame, low byte first."""
    crc = 0xFFFF
    for byte in frame:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc.to_bytes(2, "little")


def modbus(command: str | bytes) -> bytes:
    """Answer function code 3 (read holding registers) from REGISTERS and acknowledge function code 16 (write)."""
    frame = command.encode("latin-1") if isinstance(command, str) else command
    address, function = frame[0], frame[1]
    register = int.from_bytes(frame[2:4], "big")
    count = int.from_bytes(frame[4:6], "big")
    if function == 3:  # noqa: PLR2004 - Modbus function code
        data = b"".join(REGISTERS.get(register + i, 1).to_bytes(2, "big", signed=True) for i in range(count))
        reply = bytes([address, function, len(data)]) + data
    else:
        reply = frame[:6]
    return reply + crc16(reply)


CASE = Case(
    port="COM3:1",
    parameters={"Channel": "2", "Rate": "2", "OutputMax": "80", "IdleTemperature": "20"},
    values=[30.0],
    answers=[(r"", modbus)],
)
