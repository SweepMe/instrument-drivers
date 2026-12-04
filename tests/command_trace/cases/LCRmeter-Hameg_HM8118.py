"""Command trace of LCRmeter-Hameg_HM8118: frequency sweep with internal trigger, bias and averaging."""

from case import Case

CASE = Case(
    port="COM5",
    parameters={
        "SweepMode": "Frequency in Hz",
        "StepMode": "None",
        "Average": "4",
        "Integration": "Medium",
        "ValueRMS": 0.5,
        "ValueBias": 1.0,
        "Trigger": "Internal",
        "TriggerDelay": 0.0,
    },
    values=[1000, 2000],
    answers=[
        (r"^\*TRG; \*OPC\?$", "1"),
        (r"^XALL\?$", "1.0E+03,2.0E+02,3.0E+00"),
        (r"^FREQ\?$", "1.0E+03"),
        (r"^VBIA\?$", "1.000"),
    ],
)
