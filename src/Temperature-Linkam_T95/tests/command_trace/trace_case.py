"""Command trace of Temperature-Linkam_T95: two temperature points, the stage answers 'T' with 25.0 °C."""

from case import Case

# six status bytes (status, error, pump, gen status, two unused), the temperature x10 as four hex digits, CR
T_ANSWER = b"\x01\x00\x00\x00\x00\x00" + b"00FA" + b"\r"

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Temperature", "TemperatureUnit": "°C"},
    values=[25.0, 30.0],
    answers=[
        (r"^T$", T_ANSWER),
        (r"^SB1$", b"\x01\r"),
    ],
    default=b"\r",
    store=False,
)
