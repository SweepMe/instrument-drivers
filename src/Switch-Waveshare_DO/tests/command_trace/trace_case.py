"""Command trace of Switch-Waveshare_DO: Modbus FC05 frames for eight channels; the module echoes each request."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Modbus address": 2, "Channel 2": "OFF", "Channel 5": "OFF", "Channel 8": "OFF"},
    answers=[(r"", lambda command: command)],
)
