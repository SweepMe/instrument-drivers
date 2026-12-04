"""Command trace of Logger-CreaPhys_RCU001: thickness reset at the start, then thickness, rate and crystal life."""

from case import Case

STX = chr(0x02)
EOT = chr(0x03)
VALUES = {"tf": "0", "of": "0", "ct": "123.4", "co": "42.5", "ft": "1234.5", "ru": "1.25", "ol": "87.50"}


def checksum(message: str) -> str:
    """Return the two checksum characters: the byte sum modulo 256 as two digits from '0'."""
    total = sum(ord(character) for character in message) % 256
    return chr(total // 16 + 0x30) + chr(total % 16 + 0x30)


def answer(command: str) -> str:
    """Answer a read (CMD '1') with the value of the memory field, any other command with its echo."""
    command_character = command[2]
    memory = command[3:5]
    body = "1" + memory + VALUES.get(memory, "0") if command_character == "1" else command[2 : command.index(EOT)]
    message = STX + "A" + body + EOT
    return message + checksum(message)


CASE = Case(
    port="COM4",
    parameters={"Reset thickness": True},
    answers=[(r"^\x02", answer)],
)
