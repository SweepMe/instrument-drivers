"""Command trace of Logger-Keysight_816xx: parameter logging of three values in dBm, range -10 dBm, slot 1 channel 1."""

from case import Case
from responder import ieee_block

CASE = Case(
    port="GPIB0::20::INSTR",
    parameters={
        "Channel": "1",
        "Slot": "1",
        "Power unit": "dBm",
        "Power range": "-10 dBm",
        "Averaging in s": "0.1",
        "Wavelength in nm": "1550",
        "Mode": "Parameter Logging",
        "Data points": "3",
        "Trigger": "External",
    },
    answers=[
        (r"\*OPC\?", "1"),
        (r"func:stat\?", "LOGGING_STABILITY,COMPLETE"),
        # three powers in W as little-endian float32, the last one the error value of the instrument
        (r"func:res\?", ieee_block([1e-3, 2e-3, 3.402823e38], dtype="<f4")),
    ],
)
