"""Command trace of NetworkAnalyzer-BELEKTRONIG_BSG: S11 and S21 scans of 10 points from 10 MHz to 100 MHz.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the function below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

SCAN_BLOCK = b"".join(value.to_bytes(2, "big", signed=True) for value in range(-800, 0, 100))  # 8 points, 1/100 dB


def answer(command: str) -> bytes:
    """Answer a BSG0302 frame: writes (lower case) with a status byte, N20 with a serial number, S50 with a block."""
    if command[:1].islower():
        return b"\x00"
    if command.startswith("N20"):
        return (12345).to_bytes(4, "big", signed=True)
    if command.startswith("S50"):
        return SCAN_BLOCK
    return b"\x00"


CASE = Case(
    port="COM99",
    parameters={
        "Sparameters": "S11, S21",
        "SourcePower": "-10",
        "FrequencyStart": "10e6",
        "FrequencyEnd": "100e6",
        "FrequencyStepPoints": "10",
    },
    answers=[(r".", answer)],
)
