"""Command trace of SMU-AimTTi_CPXseries over COM: channel 2 sourcing voltage, two set values with measurements."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Voltage in V", "Channel": "2", "Compliance": "0.25"},
    values=[1.5, 3.25],
    idn="THURLBY THANDAR, CPX400DP, 123456, 1.00-1.00",
    answers=[
        (r"^V2O\?$", "3.250V"),
        (r"^I2O\?$", "0.120A"),
    ],
)
