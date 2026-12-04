"""Command trace of SpectrumAnalyzer-RedPitaya_STEMlab: a small buffer of 16 samples."""

from case import Case

DATA = "{" + ",".join(f"{0.01 * n:.2f}" for n in range(16)) + "}"

CASE = Case(
    port="SOCKET::192.168.0.10::5000",
    answers=[
        (r"ACQ:TRIG:STAT\?", "TD"),
        (r"ACQ:TRIG:FILL\?", "1"),
        (r"ACQ:BUF:SIZE\?", "16"),
        (r"ACQ:SOUR\d:DATA", DATA),
        (r"SYST:VERS\?", "2.00-35"),
    ],
    idn="REDPITAYA,INSTR2020,0,2.00-35",
)
