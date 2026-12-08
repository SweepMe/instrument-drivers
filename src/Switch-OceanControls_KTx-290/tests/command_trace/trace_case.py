"""Command trace of Switch-OceanControls_KTx-290: axis 2 in mm relative to the start position, with end position."""

from case import Case

CASE = Case(
    port="COM5",
    parameters={
        "Motor axis": 2,
        "Position unit": "mm",
        "Conversion factor": "100",
        "Offset": "0.5",
        "Use start position as zero": True,
        "End position": "0",
    },
    values=[1.0, 2.25],
    answers=[(r"^@2 POSN$", "@02 1000"), (r"^@2 AMOV", "@02"), (r"^@01 RSET", "KTx-290 V1.0 @01")],
    default="!",  # the end of a move, also read as confirmation
)
