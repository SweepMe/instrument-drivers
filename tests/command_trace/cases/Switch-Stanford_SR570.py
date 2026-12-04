"""Command trace of Switch-Stanford_SR570: bias voltage sweep, band pass, input offset current; the cable echoes."""

from case import Case

CASE = Case(
    port="COM99",
    parameters={
        "SweepMode": "Voltage in V",
        "Use bias voltage": True,
        "Bias voltage -5..+5 [V]": "-1.234",
        "Use input offset current": True,
        "Input offset current sign": "Positive",
        "Input offset current": "20 nA",
        "Uncalibrated input offset vernier -100..+100 [%]": 55.5,
        "Filter": "6 db bandpass",
        "High pass filter": "10 Hz",
        "Low pass filter": "3 kHz",
        "Sensitivity": "50 nA/V",
        "Gain mode": "High bandwidth",
        "Invert signal": True,
    },
    values=[0.5, -1.0],
    # The SR570 never answers; its RS-232 cable returns every command as an echo
    answers=[(r".*", lambda command: command)],
)
