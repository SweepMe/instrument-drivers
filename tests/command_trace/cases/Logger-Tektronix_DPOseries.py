"""Command trace of Logger-Tektronix_DPOseries: three slots with average, minimum and current value, Count 20."""

from case import Case

CASE = Case(
    port="TCPIP0::192.168.0.10::inst0::INSTR",
    parameters={
        "Count": "20",
        "Weighting": "5",
        "Slot 1 channel": "1",
        "Slot 1 measure type": "Frequency",
        "Slot 1 statistics": "Average",
        "Slot 3 channel": "2",
        "Slot 3 measure type": "Maximum",
        "Slot 3 statistics": "Minimum",
        "Slot 8 channel": "2",
        "Slot 8 measure type": "RMS",
        "Slot 8 statistics": "Current",
    },
    answers=[
        (r"COUN\?", "50"),
        (r"NUMACQ\?", "123"),
        (r"VALue\?", "1.25"),
        (r"MINImum\?", "0.5"),
        (r"MAXImum\?", "2.5"),
        (r"MEAN\?", "1.5"),
        (r"STDdev\?", "0.1"),
        (r"UNIts\?", '"V"'),
    ],
    idn="TEKTRONIX,DPO7354C,B010101,CF:91.1CT FV:6.4.0",
)
