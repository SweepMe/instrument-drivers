"""Command trace of Signal-BELEKTRONIG_BSG: phase sweep on channel 2 with the power set in W, two sweep points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the function below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

# Read commands are upper case and answer a big-endian integer: (value, number of bytes)
READ_ANSWERS = {
    "N20": (12345, 4),  # serial number
    "N50": (0b10, 4),  # device configuration: bit 1 = channel 2 present
    "F1": (100_000_000, 4),  # frequency in Hz
    "P1": (1000, 2),  # output power in 1/100 dBm
    "P2": (-500, 2),  # input power in 1/100 dBm
    "T9": (253, 2),  # temperature in 1/10 °C
}


def answer(command: str) -> bytes:
    """Answer a BSG0302 frame: write commands (lower case) with a status byte without error bits."""
    if command[:1].islower():
        return b"\x00"
    for prefix, (value, size) in READ_ANSWERS.items():
        if command.startswith(prefix):
            return value.to_bytes(size, "big", signed=True)
    return b"\x00"


CASE = Case(
    port="COM99",
    parameters={
        "SweepMode": "Phase in deg",
        "Channel": "2",
        "PeriodFrequencyValue": "50e6",
        "AmplitudeHiLevel": "Power in W",
        "AmplitudeHiLevelValue": "0.01",
        "Trigger": "BY_PC",
    },
    values=[-90.0, 45.0],
    answers=[(r".", answer)],
)
