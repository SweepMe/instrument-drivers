"""Command trace of LockIn-Stanford_SR830: frequency sweep, external sine, A-B input, X and phase, sync filter."""

from case import Case

CASE = Case(
    port="GPIB0::8::INSTR",
    parameters={
        "SweepMode": "Frequency in Hz",
        "Source": "External (Sine)",
        "Input": "A-B",
        "Channel1": "X",
        "Channel2": "Phi",
        "Sensitivity": "1 mV",
        "TimeConstant": "100 ms",
        "Filter2": "Sync Filter",
        "Reserve": "High Reserve",
        "Slope": "18dB",
        "Coupling": "DC",
        "Ground": "Ground",
        "WaitTimeConstants": "0.5",
    },
    values=[1234.5, 2000.0],
    answers=[
        (r"SNAP\?", "0.1,0.2,0.3,45.0,1000.0"),
        (r"OUTR\?", "0.5"),
        (r"SENS\?", "17"),
        (r"OFLT\?", "8"),
        (r"\*STB\? 1", "1"),
    ],
    idn="Stanford_Research_Systems,SR830,s/n00111,ver1.07",
    answer_queue=True,  # measure writes five queries, read_result reads their answers in order
)
