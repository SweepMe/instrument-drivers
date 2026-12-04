"""Command trace of Temperature-BelektroniG_HATControl: two temperature points, measured at 25.0 °C."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Temperature", "TemperatureUnit": "°C", "MeasureT": True},
    values=[25.0, 30.0],
    answers=[(r"^T1$", "25.0")],
    store=False,
)
