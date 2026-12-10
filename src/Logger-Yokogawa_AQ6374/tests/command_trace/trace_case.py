"""Command trace of Logger-Yokogawa_AQ6374: one sweep of trace A with the SMSR3 analysis."""

from case import Case

CASE = Case(
    port="GPIB0::1::INSTR",
    parameters={
        "Active trace": "TRA",
        "Start wavelength in nm": "1545.0",
        "Stop wavelength in nm": "1565.0",
        "Resolution in nm": "0.1",
        "Sensitivity": "HIGH1",
        "Analysis": "SMSR",
        "SMSR mode": "SMSR3",
    },
    idn="YOKOGAWA,AQ6374,00000000,01.01",
    answers=[
        (r"^:STATus:OPERation:EVENt\?$", "1"),
        (r"^:TRACe:X\? TRA$", "+1.54500000E-006,+1.55500000E-006,+1.56500000E-006"),
        (r"^:TRACe:Y\? TRA$", "-60.000,-10.000,-60.000"),
        (r"^:CALCulate:MARKer:X\? 0$", "+1.55500000E-006"),
        (r"^:CALCulate:MARKer:Y\? 0$", "-10.000"),
        (
            r"^:CALCulate:DATA\?$",
            "+1.55500000E-006,-10.000,+1.55300000E-006,-45.000,-2.00000000E-009,35.000,"
            "+1.55700000E-006,-47.000,+2.00000000E-009,37.000",
        ),
    ],
)
