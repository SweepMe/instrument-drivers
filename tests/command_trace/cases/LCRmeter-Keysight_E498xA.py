"""Command trace of LCRmeter-Keysight_E498xA: Cp-D with a bias voltage sweep, software trigger, ALC on."""

from case import Case

CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={
        "SweepMode": "Voltage bias in V",
        "StepMode": "None",
        "ValueTypeRMS": "Voltage RMS in V:",
        "ValueRMS": "0.05",
        "ValueTypeBias": "Voltage bias in V:",
        "ValueBias": "0.0",
        "Frequency": "10000",
        "OperatingMode": "Cp-D",
        "ALC": "On",
        "Integration": "Medium",
        "Average": "4",
        "Trigger": "Software",
    },
    values=[0.1, 0.2],
    answers=[
        (r"FETC\?", "+1.00000E-12,+1.00000E-03,+0,+0;+1.00000E+04;+1.00000E-01"),
        (r"FUNC:IMP\?", "CPD"),
        (r"FUNC:IMP:RANG:AUTO\?", "1"),
        (r"DISP:LINE\?", '"MEAS"'),
        (r"APER\?", "MED,1"),
        (r"^FREQ\?", "+1.00000E+03"),
        (r"AMPL:ALC\?", "0"),
        (r"CORR:LENG\?", "0"),
        (r"FUNC:IMP:RANG\?", "+0.00000E+00"),
    ],
)
