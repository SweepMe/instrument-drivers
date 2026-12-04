"""Command trace of SMU-iseg_SHR: voltage mode on channel 2 over a socket, polarity Auto, +100 V then -100 V.

The simulated SHR keeps its polarity and output state, so the polarity change of the second point runs once through
the instrument's sequence: output off, wait for the voltage to drop, change polarity, output on.
"""

from pathlib import Path

from case import Case

STATE = {"polarity": "p", "on": False, "voltage": 0.0, "ramping": False}
"""Polarity, output state, voltage set value and ramp of the simulated channel."""


def reset_state(_folder: Path) -> None:
    """Start every run with positive polarity, the output off and 0 V set."""
    STATE.update(polarity="p", on=False, voltage=0.0, ramping=False)


def set_polarity(command: str) -> str:
    """Keep the polarity of a ':CONF:OUTP:POL <p|n>' command and acknowledge it."""
    STATE["polarity"] = command.split()[1][0]
    return "1"


def set_output(command: str) -> str:
    """Keep the output state of a ':VOLT ON' or ':VOLT OFF' command and acknowledge it."""
    STATE["on"] = command.split()[1].startswith("ON")
    return "1"


def set_voltage(command: str) -> str:
    """Keep the set value of a ':VOLT <value>,(@<channel>)' command and acknowledge it."""
    STATE["voltage"] = float(command.split()[1].split(",", maxsplit=1)[0])
    STATE["ramping"] = True
    return "1"


def set_voltage_answer(_command: str) -> str:
    """Return the voltage set value as the SHR formats it."""
    return f"{STATE['voltage']:.5E}V"


def channel_status(_command: str) -> str:
    """Report one ramp (Is On, Is Voltage Ramp) after a new set value, then Is On and Is Constant Voltage."""
    if STATE["ramping"]:
        STATE["ramping"] = False
        return str(1 << 3 | 1 << 4)
    return str(1 << 3 | 1 << 7)


def measured_voltage(_command: str) -> str:
    """Return the set value while the output is on and 0 V while it is off."""
    return set_voltage_answer(_command) if STATE["on"] else "0.00000E0V"


CASE = Case(
    port="TCPIP::192.168.0.30::10001::SOCKET",
    parameters={"SweepMode": "Voltage in V", "Channel": "2", "Polarity": "Auto"},
    values=[100.0, -100.0],
    answers=[
        (r":CONF:OUTP:POL [pn]", set_polarity),
        (r":CONF:OUTP:POL\?", lambda _command: STATE["polarity"]),
        (r":VOLT (ON|OFF)", set_output),
        (r":VOLT -?[0-9.]", set_voltage),
        (r":CONF:OUTP:MODE\?", "1"),
        (r":CONF:RAMP:VOLT:(UP|DOWN)\?", "5.00000E1V/s"),
        (r":CONF:RAMP:CURR:(UP|DOWN)\?", "1.00000E-4A/s"),
        (r":READ:VOLT:LIM\?|:READ:CURR:LIM\?", "100"),
        (r":READ:VOLT\? ", set_voltage_answer),
        (r":READ:CURR\? ", "4.00000E-3A"),
        (r":READ:VOLT:NOM\?", "6.00000E3V"),
        (r":READ:CURR:NOM\?", "1.00000E-3A"),
        (r":MEAS:VOLT\?", measured_voltage),
        (r":MEAS:CURR\?", "1.00000E-6A"),
        (r":READ:CHAN:STATUS\?", channel_status),
        (r":READ:MODULE:STATUS\?|:READ:CHAN:EVENT:STATUS\?", "0"),
    ],
    idn="iseg Spezialelektronik GmbH,SHR 4060,1234567,1.00",
    prepare=reset_state,
)
