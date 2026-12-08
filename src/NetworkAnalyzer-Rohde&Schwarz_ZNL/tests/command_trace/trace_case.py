"""Command trace of NetworkAnalyzer-Rohde&Schwarz_ZNL: 5 linear points, calibration file, averaging, S11 and S21."""

import numpy as np
from case import Case
from responder import ieee_block

POINTS = 5

CASE = Case(
    port="TCPIP0::192.168.0.5::inst0::INSTR",
    parameters={
        "Correction": "On",
        "Calibration": "a.cal",
        "Sparameters": "S11;S21",
        "FrequencyStepPointsType": "Linear (points)",
        "FrequencyStart": 10e6,
        "FrequencyEnd": 50e6,
        "FrequencyStepPoints": POINTS,
        "Average": 4,
        "SourcePower": "-10",
        "IFBandwidth": "1000",
    },
    answers=[
        (r"\*OPC\?", "1"),
        (r"SSTate\?", "CAL"),
        (r"SWE:TIME\?", "0.05"),
        (r"SYST:ERR:LIST\? REMote", '"0|No error|"'),
        (r"SYST:ERR\?", '0,"No error"'),
        (r"DATA:STIM\?", ieee_block(np.linspace(10e6, 50e6, POINTS), dtype="<f4")),
        (r"DATA:TRAC\?", ieee_block(np.arange(2 * POINTS) / 10, dtype="<f4")),
        (r"MMEM:CAT\?", "a.cal,b.cal"),
        (r"FORMat:DATA\?", "REAL,32"),
        (r"TRAC:CAT\?", "'1,TrC1_S11'"),
        (r"NAME:ID\?", "1"),
        (r"CDIRectory\?", "'C:/Users'"),
    ],
    idn="Rohde-Schwarz,ZNL6,1234,2.10",
)
