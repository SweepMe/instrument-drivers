"""Command trace of LockIn-Stanford_SR86x: frequency sweep with external sine reference, A-B input, R and phase."""

from case import Case

CASE = Case(
    port="GPIB0::4::INSTR",
    parameters={
        "SweepMode": "Frequency in Hz",
        "Source": "External (Sine) @ 50 Ohms",
        "Input": "A-B @ 30 mV",
        "Sensitivity": "2 mV",
        "Channel1": "R",
        "Channel2": "Phase",
        "Slope": "18 dB",
        "Coupling": "DC",
        "Ground": "Ground",
        "Filter1": "Advanced filter off",
        "Filter2": "Sync filter off",
        "TimeConstant": "3m",
    },
    values=[1234.5, 2000.0],
    answers=[
        (r"\*OPC\?", "1"),
        (r"SCAL\?", "5"),
        (r"SNAP\?", "0.001,30.0,1000.0"),
        (r"FREQ\?", "1000.0"),
    ],
    idn="Stanford_Research_Systems,SR860,000111,v1.23",
)
