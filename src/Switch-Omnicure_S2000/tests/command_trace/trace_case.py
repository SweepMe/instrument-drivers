"""Command trace of Switch-Omnicure_S2000: iris levels with checksum; 0 closes the shutter, 120 is limited to 100."""

from case import Case

CASE = Case(
    port="COM4",
    parameters={"Shutdown lamp": True},
    values=[50, 0, 120],
    answers=[
        (r"^CONN", "READY0A"),
        (r"^DCON", "CLOSED0B"),
        (r"^GUS", "1800"),  # lamp on and ready, shutter closed
        (r"^GIL", "5000"),
        (r"^(VEB|VIO|GSN)", "12300"),
    ],
    default="Received00",
)
