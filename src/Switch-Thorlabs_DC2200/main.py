# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2026 SweepMe! GmbH (sweep-me.net)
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
# * Instrument: Thorlabs DC2200 High-Power LED Driver

from __future__ import annotations

import math
import time
from typing import Any

from pysweepme.EmptyDeviceClass import EmptyDevice


class Device(EmptyDevice):
    """Driver for the Thorlabs DC2200 high-power LED driver."""

    def __init__(self) -> None:
        """Initialize measurement and analysis parameter."""
        EmptyDevice.__init__(self)

        self.shortname = "DC2200"
        self.variables = ["LED current", "LED voltage"]
        self.units = ["A", "V"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Device Communication
        self.port_manager = True
        self.port_types = ["USB"]
        self.port_properties = {
            # The DC2200 can take several seconds to answer, e.g. right after the USB connection was opened
            "timeout": 10,
        }

        # GUI selections to device parameters
        self.terminals = {
            "LED1 (10 A)": 1,
            "LED2 (2 A)": 2,
        }
        self.operating_modes = {
            "Constant current": "CC",
            "Internal modulation": "IMOD",
            "External modulation": "EMOD",
        }
        self.modulation_shapes = {
            "Sine": "SIN",
            "Square": "SQU",
            "Triangle": "TRI",
        }

        # "Current limit in A" takes a number or this keyword to use the maximum current stored in the LED head
        self.head_maximum_keyword = "Head maximum"

        # Measurement Parameter
        self.sweep_mode: str = "Current in A"
        self.terminal: int = 1
        self.operating_mode: str = "Constant current"
        self.use_head_maximum: bool = False
        self.current_limit: float = 0.1
        self.modulation_frequency: float = 1000.0
        self.brightness_high: float = 100.0
        self.brightness_low: float = 0.0
        self.modulation_shape: str = "Sine"
        self.measure_temperature: bool = False

        # Measured values
        self.led_current: float = float("nan")
        self.led_voltage: float = float("nan")
        self.led_temperature: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        operating_mode = parameters.get("Operating mode", "Constant current")

        if operating_mode == "Internal modulation":
            sweep_modes = ["Frequency in Hz", "None"]
        elif operating_mode == "External modulation":
            sweep_modes = ["None"]
        else:
            sweep_modes = ["Current in A"]

        new_parameters: dict[str, Any] = {
            "SweepMode": sweep_modes,
            "Terminal": list(self.terminals),
            "Operating mode": list(self.operating_modes),
            "Current limit in A": self.head_maximum_keyword,
        }

        if operating_mode == "Internal modulation":
            if parameters.get("SweepMode", "Frequency in Hz") != "Frequency in Hz":
                new_parameters["Modulation frequency in Hz"] = "1000"
            new_parameters["Brightness high in %"] = "100"
            new_parameters["Brightness low in %"] = "0"
            new_parameters["Modulation shape"] = list(self.modulation_shapes)

        new_parameters["Measure head temperature"] = False

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Apply the parameters received from the SweepMe GUI or the pysweepme instance to the driver instance."""
        self.operating_mode = parameters.get("Operating mode", "Constant current")
        self.sweep_mode = parameters.get("SweepMode", "Current in A")
        self.terminal = self.terminals.get(parameters.get("Terminal", "LED1 (10 A)"), 1)

        # The limit of a head with info memory is only known after connecting, so it is resolved in initialize()
        current_limit = str(parameters.get("Current limit in A", self.head_maximum_keyword)).strip()
        self.use_head_maximum = current_limit.lower() == self.head_maximum_keyword.lower()
        if not self.use_head_maximum:
            try:
                self.current_limit = float(current_limit)
            except ValueError:
                # Fields can arrive empty while SweepMe! builds the GUI; an invalid value is reported in initialize()
                self.current_limit = float("nan")

        if self.operating_mode == "Internal modulation":
            if self.sweep_mode != "Frequency in Hz":
                self.modulation_frequency = float(parameters.get("Modulation frequency in Hz", "1000"))
            self.brightness_high = float(parameters.get("Brightness high in %", "100"))
            self.brightness_low = float(parameters.get("Brightness low in %", "0"))
            self.modulation_shape = parameters.get("Modulation shape", "Sine")

        self.measure_temperature = bool(parameters.get("Measure head temperature", False))

        self.variables = ["LED current", "LED voltage"]
        self.units = ["A", "V"]
        if self.measure_temperature:
            self.variables.append("LED temperature")
            self.units.append("°C")
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def connect(self) -> None:
        """Establish connection to device."""
        identification = self.get_identification()
        if "DC2200" not in identification:
            msg = f"Unsupported device: {identification}. Only the Thorlabs DC2200 is supported."
            raise RuntimeError(msg)

    def initialize(self) -> None:
        """Switch off an LED left on, clear the status, check the protection circuits and the connected LED head."""
        # The DC2200 rejects most settings while the LED output is on (error 20), e.g. if it was switched on at the
        # front panel or a previous run was aborted.
        if self.get_output_state():
            self.switch_output(False)

        self.clear_status()

        if self.is_interlock_tripped():
            msg = "The interlock circuit of the DC2200 is open. Close the interlock to use the LED output."
            raise RuntimeError(msg)

        head_version = self.get_head_version(self.terminal)
        if head_version <= -2:  # noqa: PLR2004 - a major version of -2 or lower means no head is connected
            self.message_box(f"Warning: No LED head detected at terminal LED{self.terminal} of the DC2200.")

        self.resolve_current_limit(head_version)

        if self.measure_temperature:
            has_sensor = head_version >= 0 and self.get_head_temperature_sensor_count(self.terminal) > 0
            if not has_sensor:
                self.message_box(
                    f"Warning: The LED head at terminal LED{self.terminal} has no temperature sensor. The LED "
                    f"temperature is returned as nan.",
                )
                self.measure_temperature = False

    def resolve_current_limit(self, head_version: int) -> None:
        """Take the current limit from the LED head or check the entered value against the head's maximum current."""
        # Only heads with onboard info memory (major version >= 0) report their maximum current
        if head_version >= 0:
            max_head_current = self.get_head_max_current(self.terminal)
            if self.use_head_maximum:
                self.current_limit = max_head_current
            elif self.current_limit > max_head_current:
                msg = (
                    f"Current limit {self.current_limit} A exceeds the maximum current {max_head_current} A of the "
                    f"LED head at terminal LED{self.terminal}. Enter a lower value or "
                    f"'{self.head_maximum_keyword}' to use the maximum of the head."
                )
                raise ValueError(msg)
        elif self.use_head_maximum:
            msg = (
                f"The LED head at terminal LED{self.terminal} has no onboard info memory, so its maximum current is "
                f"unknown. Enter the current limit in A instead of '{self.head_maximum_keyword}'."
            )
            raise ValueError(msg)

        if math.isnan(self.current_limit):
            msg = f"Invalid current limit. Enter a number in A or '{self.head_maximum_keyword}'."
            raise ValueError(msg)

    def configure(self) -> None:
        """Configure the LED output."""
        # Terminal and operating mode can only be changed while the LED output is off
        self.switch_output(False)
        self.set_terminal(self.terminal)
        self.set_operating_mode(self.operating_modes[self.operating_mode])

        max_current_limit = self.get_max_current_limit()
        if not 0 <= self.current_limit <= max_current_limit:
            msg = f"Current limit {self.current_limit} A is out of range. MIN: 0 MAX: {max_current_limit}."
            raise ValueError(msg)
        self.set_current_limit(self.current_limit)

        if self.operating_mode == "Constant current":
            # Start from zero so that switching on the output does not apply a previous setpoint
            self.set_cc_current(0.0)

        elif self.operating_mode == "Internal modulation":
            self.set_imod_brightness_high(self.brightness_high)
            self.set_imod_brightness_low(self.brightness_low)
            self.set_imod_shape(self.modulation_shapes[self.modulation_shape])
            if self.sweep_mode != "Frequency in Hz":
                self.set_imod_frequency(self.modulation_frequency)

        if self.measure_temperature:
            self.set_temperature_unit("C")

        self.check_errors()

    def poweron(self) -> None:
        """Switch on the LED output."""
        self.switch_output(True)

    def poweroff(self) -> None:
        """Switch off the LED output."""
        self.switch_output(False)

    def apply(self) -> None:
        """Set the LED current or the internal modulation frequency."""
        if self.sweep_mode == "Current in A":
            self.set_cc_current(float(self.value))
        elif self.sweep_mode == "Frequency in Hz":
            self.set_imod_frequency(float(self.value))
        self.check_errors()

    def read_result(self) -> None:
        """Measure LED current, voltage and optionally the LED head temperature."""
        self.led_current = self.measure_current()
        self.led_voltage = self.measure_voltage()
        if self.measure_temperature:
            self.led_temperature = self.measure_head_temperature()

    def call(self) -> list[float]:
        """Return the measured values."""
        results = [self.led_current, self.led_voltage]
        if "LED temperature" in self.variables:
            results.append(self.led_temperature)
        return results

    """ here, communication commands are wrapped into python convenience functions """

    def get_identification(self) -> str:
        """Return the device identification string."""
        return str(self.port.query("*IDN?").strip())

    def clear_status(self) -> None:
        """Clear all event registers and the error queue."""
        self.port.write("*CLS")

    def check_errors(self) -> None:
        """Read the error queue and raise an exception if the device reports an error."""
        errors = []
        for _ in range(10):  # the error queue holds up to 10 entries
            response = self.port.query("SYST:ERR?").strip()
            if int(response.split(",")[0]) == 0:
                break
            errors.append(response)

        if errors:
            msg = "The DC2200 reported errors: " + "; ".join(errors)
            raise RuntimeError(msg)

    def is_interlock_tripped(self) -> bool:
        """Return True if the interlock circuit protection is tripped."""
        return bool(self.port.query("OUTP:PROT:INTL?").strip() == "1")

    def get_head_identification(self, terminal: int) -> str:
        """Return the LED head identification string, e.g. 'Thorlabs,M365F1,M00123456,1.0.0'."""
        return str(self.port.query(f"SYST:TERM{terminal}:HTYP?").strip())

    def get_head_version(self, terminal: int) -> int:
        """Return the major version of the LED head memory: -1 = custom head without memory, -2 = no head."""
        # The manual gives the version both as separate fields 'major,minor,subminor' and as 'major.minor.subminor'
        fields = self.get_head_identification(terminal).replace('"', "").split(",")
        version = ".".join(fields[3:])
        return int(version.split(".")[0])

    def get_head_max_current(self, terminal: int) -> float:
        """Return the maximum LED forward current in A specified by the head's onboard info memory."""
        return float(self.port.query(f"SYST:TERM{terminal}:HEAD:CURR?"))

    def get_head_temperature_sensor_count(self, terminal: int) -> int:
        """Return the number of temperature sensors of the LED head."""
        return int(float(self.port.query(f"SYST:TERM{terminal}:HEAD:TEMP?")))

    def set_output_state(self, output_state: bool) -> None:
        """Switch the LED output on or off."""
        self.port.write(f"OUTP {'ON' if output_state else 'OFF'}")

    def get_output_state(self) -> bool:
        """Return True if the LED output is on."""
        return bool(self.port.query("OUTP?").strip() in ("1", "ON"))

    def switch_output(self, state: bool, timeout: float = 5.0) -> None:
        """Switch the LED output on or off and wait until the DC2200 reports the new state.

        Waiting ensures that the DC2200 has finished switching before the next command is sent or the port is closed.
        """
        self.set_output_state(state)
        deadline = time.monotonic() + timeout
        while self.get_output_state() != state:
            if time.monotonic() > deadline:
                # The error queue tells why the output did not switch, e.g. an open interlock or a missing LED head
                self.check_errors()
                msg = f"The LED output of the DC2200 did not switch {'on' if state else 'off'} within {timeout} s."
                raise TimeoutError(msg)
            time.sleep(0.1)

    def set_terminal(self, terminal: int) -> None:
        """Select the output terminal: 1 = LED1 (10 A, 12 pin), 2 = LED2 (2 A, 4 pin)."""
        self.port.write(f"OUTP:TERM {terminal}")

    def set_operating_mode(self, operating_mode: str) -> None:
        """Set the LED operating mode. Possible values: CC, CB, PWM, PULS, IMOD, EMOD, TTL."""
        self.port.write(f"SOUR:MODE {operating_mode}")

    def get_max_current_limit(self) -> float:
        """Return the maximum settable LED current limit in A."""
        return float(self.port.query("SOUR:CURR:LIM? MAX"))

    def set_current_limit(self, current_limit: float) -> None:
        """Set the LED current limit in A."""
        self.port.write(f"SOUR:CURR:LIM {current_limit}")

    def set_cc_current(self, current: float) -> None:
        """Set the constant current mode forward current in A. The setpoint must not exceed the current limit."""
        if not 0 <= current <= self.current_limit:
            msg = f"Current setpoint {current} A is out of range. MIN: 0 MAX: {self.current_limit} (current limit)."
            raise ValueError(msg)

        self.port.write(f"SOUR:CCUR {current}")

    def set_imod_brightness_high(self, brightness: float) -> None:
        """Set the internal modulation maximum brightness in % of the limit current."""
        self.port.write(f"SOUR:IMOD:HIGH {brightness}")

    def set_imod_brightness_low(self, brightness: float) -> None:
        """Set the internal modulation minimum brightness in % of the limit current."""
        self.port.write(f"SOUR:IMOD:LOW {brightness}")

    def set_imod_frequency(self, frequency: float) -> None:
        """Set the internal modulation frequency in Hz."""
        self.port.write(f"SOUR:IMOD:FREQ {frequency}")

    def set_imod_shape(self, shape: str) -> None:
        """Set the internal modulation shape. Possible values: SIN, SQU, TRI."""
        self.port.write(f"SOUR:IMOD:FUNC {shape}")

    def set_temperature_unit(self, unit: str) -> None:
        """Set the temperature unit. Possible values: C, F, K."""
        self.port.write(f"UNIT:TEMP {unit}")

    def measure_current(self) -> float:
        """Perform an LED current measurement and return the result in A."""
        return float(self.port.query("MEAS:CURR?"))

    def measure_voltage(self) -> float:
        """Perform an LED voltage measurement and return the result in V."""
        return float(self.port.query("MEAS:VOLT?"))

    def measure_head_temperature(self) -> float:
        """Perform an LED head temperature measurement and return the result in the set temperature unit."""
        return float(self.port.query("MEAS:TEMP?"))
