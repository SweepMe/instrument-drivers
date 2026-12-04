"""Command trace of Switch-Keithley_3706A: closes channel lists with a backplane relay, slot-wise."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={
        "SweepMode": "Channels",
        "Switch settling time in ms": 0,
        "Closed backplane relays": "1911",
        "Closing function": "exclusiveslotclose",
    },
    values=["1101, 1201", "1102"],
)
