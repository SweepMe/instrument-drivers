# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# SweepMe! driver
# * Module: Switch
# * Instrument: Landgraf HLL LA-1xx

"""SweepMe! Switch driver for the syringe pumps LA-100, LA-102, LA-110, LA-120, LA-160, LA-180 and LA-190."""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Millimeters = Annotated[float, Unit("mm")]
SafeModeTimeout = Annotated[int, Unit("s"), Range(0, 255)]
RateUnit = Literal["UM", "MM", "UH", "MH"]
VolumeUnit = Literal["ML", "UL"]
PumpingDirection = Literal["INF", "WDR", "REV"]

STX = "\x02"
"""Start of every message of the pump."""

ETX = "\x03"
"""End of every message of the pump."""

READ_TIMEOUT_S = 3.0
"""Time in s to receive a complete reply."""

# Status character of every reply -> meaning
STATUS_CODES: dict[str, str] = {
    "I": "Infusing",
    "W": "Withdrawing",
    "S": "Pumping program stopped",
    "P": "Pumping program paused",
    "T": "Timed paused phase",
    "U": "Operational trigger wait (user wait)",
    "X": "Purging",
}

# Alarm character -> meaning
ALARM_CODES: dict[str, str] = {
    "R": "Pump was reset (power was interrupted)",
    "S": "Pump motor stalled",
    "T": "Safe mode communications time out",
    "E": "Pumping Program error",
    "O": "Pumping Program Phase is out of range",
}

# GUI label -> rate unit of the RAT command; the labels use the Greek letter mu (U+03BC)
RATE_UNITS: dict[str, str] = {
    "μl / hr": "UH",
    "μl / min": "UM",
    "ml / hr": "MH",
    "ml / min": "MM",
}

# GUI label -> volume unit of the VOL command; the label of microliters uses the micro sign (U+00B5)
VOLUME_UNITS: dict[str, str] = {
    "ml": "ML",
    "µl": "UL",
}


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def to_float(key: str, raw: Any) -> float:  # noqa: ANN401 - a GUI value of any type
    """Convert a GUI value to float, or raise a ValueError naming the field."""
    try:
        return float(raw)
    except (ValueError, TypeError) as e:
        msg = f"{key} must be a number, not '{raw}'."
        raise ValueError(msg) from e


class Device(EmptyDevice):
    """Driver for the syringe pumps LA-1xx of Landgraf HLL.

    At each point, the driver runs a single phase pumping program with the rate and volume of the GUI.
    """

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "LA-100"

        self.variables = ["Rate", "Volume", "Volume, infused", "Volume, withdrawn", "is finished"]
        self.units = ["μl / hr", "ml", "ml", "ml", ""]
        self.plottype = [True, True, True, True, True]
        self.savetype = [True, True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM"]

        self.port_properties = {
            "timeout": 1,
            "baudrate": 19200,  # possible values 19200, 9600, 2400, 1200, or 300
            "EOL": "",
            "bytesize": 8,
            "stopbits": 1,
            "parity": "N",
        }

        self._is_safemode: bool = False

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.address: Any = 0  # the GUI value, converted to int in every message
        self.rate_unit: str = "μl / hr"
        self.volume_unit: str = "ml"

        # values converted from the GUI in initialize() and configure()
        self.diameter: float = 20.0
        self.volume_unit_code: str = "ML"
        self.rate_unit_code: str = "UH"
        self.rate: float = 0.0
        self.volume: float = 0.0

        # results
        self.rate_set: float = float("nan")
        self.volume_set: float = float("nan")
        self.vol_infused: float = float("nan")
        self.vol_withdrawn: float = float("nan")
        self.is_finished: bool = False

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "Address": list(range(0, 99, 1)),
            "SweepMode": ["None"],
            "Diameter in mm": 20.0,
            "RS-232 protocol": ["Basic mode"],  # "Safe mode" is not supported yet
            "": None,
            "Rate unit": list(RATE_UNITS),
            "Rate": "0.0",
            " ": None,
            "Volume unit": list(VOLUME_UNITS),
            "Volume": "0.0",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and set the units of the returned variables."""
        self.gui_parameters = parameters
        self.address = parameters.get("Address", 0)
        self.rate_unit = parameters.get("Rate unit", "μl / hr")
        self.volume_unit = parameters.get("Volume unit", "ml")

        self.variables = ["Rate", "Volume", "Volume, infused", "Volume, withdrawn", "is finished"]
        self.units = [self.rate_unit, self.volume_unit, self.volume_unit, self.volume_unit, ""]
        self.plottype = [True, True, True, True, True]
        self.savetype = [True, True, True, True, True]

    def initialize(self) -> None:
        """Set up a single phase pumping program and send diameter and volume unit."""
        self.set_phase(2)
        self.set_phase_function("STP")
        self.set_phase(1)
        self.set_phase_function("RAT")

        # Diameter and volume unit are sent here, not in configure(), so they are converted here
        self.diameter = to_float("Diameter in mm", self.gui_parameters.get("Diameter in mm", 20.0))
        self.set_diameter(self.diameter)
        self.volume_unit_code = lookup(VOLUME_UNITS, "Volume unit", self.volume_unit)
        self.set_volume_unit(self.volume_unit_code)

        self.set_rate(0.0, "UH")
        self.set_volume(0.0)

    def configure(self) -> None:
        """Convert and check rate and volume, then send direction, rate and volume."""
        self.rate_unit_code = lookup(RATE_UNITS, "Rate unit", self.rate_unit)
        self.rate = to_float("Rate", self.gui_parameters.get("Rate", "0.0"))
        self.volume = to_float("Volume", self.gui_parameters.get("Volume", "0.0"))

        self.set_pumping_direction("WDR" if self.rate < 0.0 else "INF")
        self.set_rate(self.rate, self.rate_unit_code)
        self.set_volume(self.volume)

    def unconfigure(self) -> None:
        """Stop the pumping program."""
        self.stop_program()  # this might just pause a running program
        self.stop_program()  # this finally stops the program

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Send only rate or volume when they change during the run."""
        if "Rate" in keys:
            self.rate = to_float("Rate", parameters.get("Rate", "0.0"))
            self.set_pumping_direction("WDR" if self.rate < 0.0 else "INF")
            self.set_rate(self.rate, self.rate_unit_code)

        if "Volume" in keys:
            self.volume = to_float("Volume", parameters.get("Volume", "0.0"))
            self.set_volume(self.volume)

    def start(self) -> None:
        """Stop a running program, clear the dispensed volumes and run the program."""
        self.stop_program()  # this might just pause a running program
        self.stop_program()  # this finally stops the program
        self.clear_dispensed_volume()
        self.run_program()

    def measure(self) -> None:
        """Wait until the program has finished, then read rate, volume and dispensed volumes."""
        self.wait_for_program()

        self.rate_set = self.get_rate()
        self.volume_set = self.get_volume()
        self.vol_infused, self.vol_withdrawn = self.get_dispensed_volumes()
        self.is_finished = self.is_program_done()

    def call(self) -> tuple[float, float, float, float, bool]:
        """Return rate, volume, infused and withdrawn volume and whether the program has finished."""
        return self.rate_set, self.volume_set, self.vol_infused, self.vol_withdrawn, self.is_finished

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the model and firmware version of the pump (VER)."""
        self.send_message("VER")
        _status, answer = self.read_message()
        return answer

    @command(returns=("status",), reads="state")
    def get_status(self) -> str:
        """Return the status character of the pump, e.g. 'I' for infusing or 'S' for stopped."""
        self.send_message("DIS")
        status, _ = self.read_message()
        return status

    @command(returns=("program_done",), reads="state", composite=True)
    def is_program_done(self) -> bool:
        """Return whether the pump neither infuses nor withdraws."""
        return self.get_status() not in ["I", "W"]

    @command(composite=True)
    def wait_for_program(self) -> None:
        """Wait until the pumping program has finished; a stop of the run ends the wait."""
        while not self.is_run_stopped():
            if self.is_program_done():
                break

    @command(warnings="Resets the address of the pump to 0: a driver set to another address no longer reaches it.")
    def reset(self) -> None:
        """Clear the program memory and reset the communication to Basic mode and address 0 (*RESET)."""
        # A special system command that the pump accepts regardless of its current address
        self.send_message("*RESET")
        self.read_message()

    @command(returns=("address",), reads="state")
    def get_address(self) -> str:
        """Return the network address of the pump (*ADR)."""
        self.send_message("*ADR")
        _status, answer = self.read_message()
        return answer

    # check_driver: ignore DC008 - the Safe mode frame must be sent raw, it is not a Basic mode message
    @command(composite=True)
    def set_basic_mode(self) -> None:
        """Switch the pump from Safe mode back to Basic mode."""
        self.port.write_raw((STX + chr(0x08) + "SAF0" + chr(0x55) + chr(0x43) + ETX).encode("ascii"))
        self.set_safe_mode(0)
        self._is_safemode = False

    @command(warnings="A timeout above 0 switches the pump to Safe mode, which this driver cannot talk to yet.")
    def set_safe_mode(self, safe_mode_timeout: SafeModeTimeout) -> None:
        """Set the Safe mode timeout after which the pump raises an alarm without communication; 0 is Basic mode."""
        self.send_message(f"SAF {safe_mode_timeout}")
        self._is_safemode = safe_mode_timeout != 0

    @command(kind="run")
    def run_program(self, phase: int | None = None) -> None:
        """Run the pumping program, from the given phase or from the current one."""
        self.send_message("RUN" if phase is None else f"RUN{phase}")
        self.read_message()

    @command
    def stop_program(self) -> None:
        """Stop the pumping program; a running program is paused first and stopped by a second call."""
        self.send_message("STP")
        self.read_message()

    @command
    def set_phase(self, phase: int) -> None:
        """Select the program phase that the following phase commands act on."""
        self.send_message(f"PHN{phase}")
        self.read_message()

    @command(returns=("phase",), reads="setpoint")
    def get_phase(self) -> int:
        """Return the selected program phase."""
        self.send_message("PHN")
        _status, answer = self.read_message()
        return int(answer)

    @command
    def set_phase_function(self, phase_function: str) -> None:
        """Set the function of the selected phase, e.g. RAT (pumping rate), STP (stop), PAS 10 (pause 10 s).

        Rate functions: RAT pumping rate, INC increment rate, DEC decrement rate.
        Other functions: STP stop pump, JMP <phase> jump to phase, LOP <count> loop to the previous loop start,
        PRI program selection input, PRL <count> program selection label, LPS loop start phase, LPE loop end phase,
        PAS <seconds> pause, IF <phase> jump to phase if the program input pin is low, EVN <phase> event trigger
        trap, EVS <phase> event square wave trigger trap, EVR event trigger reset, BEP short beep, OUT <TTL level>
        set the programmable output pin.
        """
        self.send_message(f"FUN {phase_function}")
        self.read_message()

    @command(returns=("phase_function",), reads="setpoint")
    def get_phase_function(self) -> str:
        """Return the function of the selected phase."""
        self.send_message("FUN")
        _status, answer = self.read_message()
        return answer

    @command
    def set_diameter(self, diameter: Annotated[Millimeters, Range(0.1, 50.0)]) -> None:
        """Set the inner diameter of the syringe; up to 14 mm the pump uses microliters, above milliliters."""
        self.send_message(f"DIA{diameter:1.2f}")
        self.read_message()

    @command(returns=("diameter",), reads="setpoint")
    def get_diameter(self) -> str:
        """Return the inner diameter of the syringe in mm as answered by the pump."""
        self.send_message("DIA")
        _status, answer = self.read_message()
        return answer

    @command
    def set_rate(self, rate: float, rate_unit: RateUnit) -> None:
        """Set the pumping rate (sign ignored) in UM (μl/min), MM (ml/min), UH (μl/hr) or MH (ml/hr)."""
        self.send_message(f"RAT{abs(rate):1.4g}{rate_unit}")
        self.read_message()

    @command(returns=("rate",), reads="setpoint")
    def get_rate(self) -> float:
        """Return the pumping rate in the rate unit that was set."""
        self.send_message("RAT")
        _status, answer = self.read_message()
        return float(answer[:-2])

    @command
    def set_volume(self, volume: float) -> None:
        """Set the volume to be dispensed (sign ignored) in the volume unit of the pump."""
        self.send_message(f"VOL{abs(volume):1.4g}")
        self.read_message()

    @command(returns=("volume",), reads="setpoint")
    def get_volume(self) -> float:
        """Return the volume to be dispensed in the volume unit of the pump."""
        self.send_message("VOL")
        _status, answer = self.read_message()
        return float(answer[:-2])

    @command
    def set_volume_unit(self, volume_unit: VolumeUnit) -> None:
        """Set the volume unit: ML for milliliters or UL for microliters."""
        self.send_message(f"VOL{volume_unit}")
        self.read_message()

    @command(returns=("infused_volume", "withdrawn_volume"))
    def get_dispensed_volumes(self) -> tuple[float, float]:
        """Return the infused and the withdrawn volume in the volume unit of the pump."""
        self.send_message("DIS")
        _status, answer = self.read_message()
        infused_volume = float(answer.replace("I", "").split("W")[0])
        withdrawn_volume = float(answer.replace("I", "").split("W")[1][:-2])
        return infused_volume, withdrawn_volume

    # check_driver: ignore DC008 - both volume counters are cleared together, the pump has no command for both
    @command(composite=True)
    def clear_dispensed_volume(self) -> None:
        """Clear the infused and the withdrawn volume."""
        self.send_message("VOLINF")
        self.read_message()
        self.send_message("VOLWDR")
        self.read_message()

    @command
    def set_pumping_direction(self, pumping_direction: PumpingDirection) -> None:
        """Set the pumping direction: INF infuse, WDR withdraw, REV reverse the current direction."""
        self.send_message(f"DIR{pumping_direction}")
        self.read_message()

    @command(returns=("pumping_direction",), reads="setpoint")
    def get_pumping_direction(self) -> str:
        """Return the pumping direction, INF or WDR."""
        self.send_message("DIR")
        _status, answer = self.read_message()
        return answer

    # --- Helpers ---

    # check_driver: ignore DC004 - kept for scripts that use the old name; get_identification is the command
    def get_version(self) -> str:
        """Return the model and firmware version of the pump; kept for scripts, same as get_identification."""
        return self.get_identification()

    # check_driver: ignore DC004 - the Basic mode framing used by every command, not a command itself
    def send_message(self, cmd: str) -> None:
        """Send a command in Basic mode: the address in front (not for system commands with *), CR at the end."""
        if self._is_safemode:
            msg = "Safe mode communication is not supported yet. Switch the pump to Basic mode."
            raise NotImplementedError(msg)

        msg = cmd if cmd.startswith("*") else f"{int(self.address):02d}{cmd}"
        self.port.write(msg + "\r")

    # check_driver: ignore DC004 - reads the reply of every command, not a command itself
    def read_message(self) -> tuple[str, str]:
        """Read one reply framed by STX and ETX and return its status character and its answer."""
        msg = ""

        starttime = time.perf_counter()
        while True:
            msg += self.port.read(1)
            if msg[-1] == ETX:
                break
            if time.perf_counter() - starttime > READ_TIMEOUT_S:
                error = f"No complete reply from the pump within 3 s, received so far: {msg!r}"
                raise TimeoutError(error)

        if msg[0] != STX:
            error = f"The reply of the pump does not start with the STX character: {msg!r}"
            raise ValueError(error)

        if self._is_safemode:
            # Safe mode replies carry a length byte and a CRC (see crc16), which are not supported yet
            error = "Safe mode communication is not supported yet. Switch the pump to Basic mode."
            raise NotImplementedError(error)

        response = msg[1:-1]  # stripping off STX and ETX

        status = response[2]  # response[:2] is the address
        answer = response[3:]

        self.check_status(status)

        return status, answer

    @staticmethod
    def check_status(status: str) -> None:
        """Raise if the status character of a reply is unknown, e.g. an alarm."""
        if status not in STATUS_CODES:
            msg = f"Unknown status character '{status}' received from the pump. Known are {list(STATUS_CODES)}."
            raise ValueError(msg)

    @staticmethod
    def crc16(data: bytearray, offset: int, length: int) -> int:
        """Return the CRC-16 (CCITT) needed by Safe mode; taken from https://stackoverflow.com/questions/35205702."""
        if data is None or offset < 0 or (offset > len(data) - 1 and offset + length > len(data)):
            return 0
        crc = 0xFFFF
        for i in range(length):
            crc ^= data[offset + i] << 8
            for _ in range(8):
                crc = (crc << 1) ^ 0x1021 if crc & 0x8000 > 0 else crc << 1
        return crc & 0xFFFF
