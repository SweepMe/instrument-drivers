"""Command trace of Logger-JEVATEC_JEVAmetVCU over COM (RS232): unit setup, two pressure readings of channel 1."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Channel": 1, "Unit": "mbar", "Communication": "RS232"},
    values=[None, None],
    answers=[
        (r"SGP", "OK"),
        (r"RPV", "0,\t1.23E-03"),
        (r"RVN", "VCU 1.0"),
        (r"RSA", "05"),
    ],
)
