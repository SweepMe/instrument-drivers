"""Command trace of SpectrumAnalyzer-Rohde&Schwarz_FPCseries.

10 kHz resolution bandwidth, auto video bandwidth, 10 dB attenuation, preamplifier off, one sweep of a 5-point trace.
"""

from case import Case
from responder import ieee_block

CASE = Case(
    port="GPIB0::20::INSTR",
    parameters={
        "Resolution bandwidth": "10 kHz",
        "Video bandwidth": "Auto",
        "Attenuation": "10 dB",
        "Preamplifier": "Off",
    },
    values=[None],
    answers=[
        (r"^SENS:FREQ:START\?", "840000000"),
        (r"^SENS:FREQ:STOP\?", "860000000"),
        (r"^SWE:TIME\?", "0.1"),
        (r"^TRAC:DATA\?", ieee_block([-80.5, -75.25, -20.0, -75.0, -81.0], dtype="<f4")),
    ],
)
