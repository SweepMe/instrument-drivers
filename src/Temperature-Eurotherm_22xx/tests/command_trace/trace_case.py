"""Command trace of Temperature-Eurotherm_22xx: EI-Bisync, setpoint sweep to 30 °C with ramp rate and output limit."""

from case import Case

# EI-Bisync mnemonic -> value the controller answers
VALUES = {"PV": "25.0", "SL": "30.0", "OP": "10.0", "HO": "100.0", "LO": "0.0", "mA": "0", "RR": "1.0"}

STX, ETX, ENQ, ACK = "\x02", "\x03", "\x05", "\x06"


def checksum(message: str) -> str:
    """Return the block check character: the XOR of all characters."""
    bcc = 0
    for character in message:
        bcc ^= ord(character)
    return chr(bcc)


def ei_bisync(command: str | bytes) -> str:
    """Answer a read ([EOT]GGUU[CHAN]C1C2[ENQ]) with its value and a write with ACK."""
    text = command.decode("latin-1") if isinstance(command, bytes) else command
    if not text.endswith(ENQ):
        return ACK
    body = text[5:-1]  # [CHAN]C1C2 after EOT and the four address characters
    payload = body + VALUES.get(body[-2:], "1.0") + ETX
    return STX + payload + checksum(payload)


CASE = Case(
    port="COM3:EI1",
    parameters={"Rate": "2", "OutputMax": "80", "IdleTemperature": "20"},
    values=[30.0],
    answers=[(r"", ei_bisync)],
)
