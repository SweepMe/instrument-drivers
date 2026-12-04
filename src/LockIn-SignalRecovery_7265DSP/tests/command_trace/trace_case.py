"""Command trace of LockIn-SignalRecovery_7265DSP: frequency sweep, auto sensitivity and auto time constant."""

from case import Case

CASE = Case(
    port="GPIB0::13::INSTR",
    parameters={
        "SweepMode": "Oscillator frequency in Hz",
        "OscillatorAmplitude": 0.1,
        "Input": "Voltage A, Front",
        "Sensitivity": "Auto sensitivity",
        "TimeConstant": "Auto time - 10 periods",
        "Gain": "20 dB",
        "Filter1": "50 Hz notch filter",
        "Filter2": "Sync filter on",
        "WaitTimeConstants": 1.0,
    },
    values=[1000, 2000],
    answers=[
        (r"^ST$", "0"),
        (r"^ACGAIN$", "3"),
        (r"^MAG\.$", "1.0E-03"),
        (r"^PHA\.$", "45.0"),
        (r"^FRQ\.$", "1.0E+03"),
        (r"^SEN\.$", "1.0E-03"),
        (r"^TC\.$", "1.0E-05"),
        (r"^NHZ\.$", "1.0E-08"),
    ],
)
