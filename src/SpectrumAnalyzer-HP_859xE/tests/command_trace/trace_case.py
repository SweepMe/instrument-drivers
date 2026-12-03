"""Command trace of SpectrumAnalyzer-HP_859xE: max hold of 2 sweeps, center and span, video averaging."""

from case import Case

CASE = Case(
    port="GPIB0::18::INSTR",
    parameters={
        "Frequency label 1": "Center frequency in Hz:",
        "Frequency value 1": "900E06",
        "Frequency label 2": "Frequency span in Hz:",
        "Frequency value 2": "1.8E09",
        "Reference level in dBm": "0.0",
        "Resolution bandwidth": "10 kHz",
        "Video bandwidth": "Auto",
        "Video averaging": True,
        "Trace mode": "Max hold",
        "Trace mode integration": "2",
    },
    values=[1],
    answers=[
        (r"TRA\?", ",".join(["-50.00"] * 401)),
    ],
)
