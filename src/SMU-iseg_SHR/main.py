# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
#
# SweepMe! driver
# * Module: SMU
# * Instrument: iseg SHR

"""SweepMe! SMU driver for the iseg SHR high-voltage source with integrated current measurement."""

from __future__ import annotations

import contextlib
import importlib
import time
from collections.abc import Callable
from typing import Annotated, Any, Literal

import shr
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.PortManager import PortManager
from pysweepme.Ports import Port

# Reload the shr module to ensure the latest version is used
importlib.reload(shr)
from shr import IsegDevice  # noqa: E402 - imported after the reload above

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
VoltsPerSecond = Annotated[float, Unit("V/s")]
AmperesPerSecond = Annotated[float, Unit("A/s")]
Seconds = Annotated[float, Unit("s")]
Polarity = Literal["p", "n"]

SWEEP_MODES: list[str] = ["Voltage in V", "Current in A"]

# GUI polarity option -> polarity set in configure; "Auto" sets the polarity by the sign of each set value
POLARITY_MODES: dict[str, str] = {"Auto": "", "Positive": "p", "Negative": "n"}

# Output modes used until the instrument has been asked for its own (GUI label -> output mode number)
DEFAULT_MODES: dict[str, int] = {"2kV/4mA": 1, "4kV/3mA": 2, "6kV/2mA": 3}

# Averaging steps of the digital filter supported by the instrument
AVERAGES: list[int] = [1, 16, 64, 256, 512, 1024]

MINIMUM_CURRENT = 20e-6
"""Smallest current in A set in current mode; lower currents change the voltage ramp rate."""

CONSTANT_VOLTAGE_THRESHOLD = 6
"""Below this voltage in V the instrument does not report 'Is Constant Voltage'."""

COMPLIANCE_FRACTION = 0.95
"""Fraction of the compliance above which the output counts as in compliance."""

MODE_QUERY_INTERVAL = 10
"""Seconds within which the GUI reuses the output modes queried before instead of asking the instrument again."""


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def parse_ramp_rate(text: str) -> tuple[str, float]:
    """Split a ramp rate such as '50 V/s' into its unit ('V/s' or 'A/s') and its number."""
    text = str(text).strip()
    for unit in ("V/s", "A/s"):
        if text.endswith(unit):
            number = text.removesuffix(unit).strip()
            try:
                return unit, float(number)
            except ValueError as e:
                msg = f"Ramp rate '{text}' is not a number followed by V/s or A/s, e.g. '50 V/s'."
                raise ValueError(msg) from e
    msg = f"Ramp rate '{text}' has no supported unit. Use V/s or A/s, e.g. '50 V/s'."
    raise ValueError(msg)


class Device(EmptyDevice, IsegDevice):
    """Driver for the iseg SHR."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "SHR"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = True
        self.port_types = [
            "COM",
            # TCPIP is not offered: the instrument must then be installed as raw socket via NI MAX; SOCKET is direct
            "SOCKET",
        ]
        self.port_properties = {
            "timeout": 0.5,
            "SOCKET_EOLwrite": "\r\n",
            "SOCKET_EOLread": "\r\n",
        }

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.channel: int | str = 0
        self.sweepmode: str = "Voltage in V"

        # Polarity
        self.polarity_mode: str = "Auto"
        self.output_polarity: str = ""

        self.average: int = 64

        self.ramp_unit: str = "V/s"
        self.ramp_rate: float = 100.0
        self.modes: dict[str, int] = dict(DEFAULT_MODES)
        self.mode: str = "2kV/4mA"
        self.compliance: float = 0.004  # Default compliance for 2kV/4mA mode in A
        self.nominal_voltage: float = 0.0
        """The maximum output voltage of the device. This is used to determine the voltage accuracy for low voltages."""

        self.measured_voltage: float = 0.0
        self.measured_current: float = 0.0

        self.last_query_time: float = 0.0
        self.measurement_is_running: bool | None = None
        """Flag to indicate if a measurement is running to avoid querying the supported modes during measurement."""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Returns a dictionary with keys and values to generate GUI elements in the SweepMe! GUI."""
        port_string = parameters.get("Port", "")
        channel = parameters.get("Channel", "0")
        if port_string:
            self.modes = self.get_supported_modes_with_fallback(port_string, channel)

        return {
            "SweepMode": list(SWEEP_MODES),
            "Channel": ["0", "1", "2", "3"],
            "Compliance": "0.004",  # 4 mA compliance for 2kV/4mA mode
            # Averaging is not offered: the instrument sets it for all channels at once
            "Mode": list(self.modes),
            "Polarity": list(POLARITY_MODES),
            "Ramp rate": "50 V/s",
        }

    # check_driver: ignore DC004 - a helper of update_gui_parameters, not a command
    def get_supported_modes_with_fallback(self, port_string: str, channel: str) -> dict[str, int]:
        """Get the supported modes with a fallback if the time since the last query is too short.

        This function queries the supported output modes from the device.
        Do not query the modes if:
        - The time since the last query is less than 10 seconds to avoid flooding increased GUI loading times.
        - The measurement is running to avoid communication issues.
        - The port cannot be opened, e.g., if the device is not connected or the port string is invalid.

        As a fallback, return self.modes (Which might have been updated on an earlier run of apply_gui_parameters).
        """
        # Check the parameter store if the modes have been queried before
        # Data is saved as dictionary of format {'modes': {mode_string: mode_number}, 'last_query_time': time}}
        # key must include port_string and channel to distinguish between multiple connected devices and channels
        parameter_key = f"{port_string}_{channel}"
        saved_parameters = self.restore_parameter(parameter_key)

        # 10s time between queries should be sufficient to only query once during the GUI loading and small enough to
        # update if a new device is connected
        # If the measurement is running, do not query the modes to avoid communication issues
        if saved_parameters is not None and (
            time.time() - saved_parameters.get("last_query_time", 0) < MODE_QUERY_INTERVAL
            or self.measurement_is_running
        ):
            modes = saved_parameters.get("modes", {})
            if modes:
                return modes

        # check if self.port is already open
        close_port = False

        port_not_ready = (
            not hasattr(self, "port")
            or self.port is None
            or not self.port
            or not self.port.port_properties.get("is_open", False)
        )

        if port_not_ready:
            try:
                port_manager = PortManager()
                self.port = port_manager.get_port(port_string, self.port_properties)

                # Need to double-check if self.port is a valid Port instance, as the PortManager might ignore
                # Exceptions during port opening and return False or None
                if not isinstance(self.port, Port):
                    return self.modes
            except Exception:  # the GUI must still open when the port cannot be opened
                return self.modes
            else:
                close_port = True

        # Set the channel to allow querying modes for a specific channel
        self.channel = int(channel)

        try:
            # Create supported modes dictionary
            mode_numbers = self.get_supported_output_modes()
            voltage_modes = self.get_supported_voltage_modes()
            current_modes = self.get_supported_current_modes()

            supported_modes = {}
            for n, number in enumerate(mode_numbers):
                voltage_range = float(voltage_modes[n]) / 1000  # Convert V to kV
                current_range = float(current_modes[n]) * 1000  # Convert A to mA
                mode_string = f"{int(voltage_range)}kV/{int(current_range)}mA"
                supported_modes[mode_string] = number

            self.store_parameter(parameter_key, {"modes": supported_modes, "last_query_time": time.time()})
        except Exception:  # an instrument that does not answer keeps the known modes
            supported_modes = self.modes
        finally:
            # close if it was not opened before
            if close_port:
                with contextlib.suppress(Exception):
                    self.port.close()

        return supported_modes

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks the values."""
        self.gui_parameters = parameters

        # The port decides whether the echo of a COM connection is read, and initialize() already addresses the
        # channel: both are needed before configure()
        self.port_string = parameters.get("Port", "")
        self.channel = parameters.get("Channel", 0)

    def initialize(self) -> None:
        """Initialize the device. This function is called only once at the start of the measurement."""
        self.measurement_is_running = True
        self.port.clear()
        self.clear_event_status()

        # The reset also sets the ramp rates back to their defaults; they are set again in configure()
        self.reset()
        self.set_local_lockout(True)
        self.nominal_voltage = self.get_voltage_nominal()
        self.output_polarity = self.get_output_polarity()

    def deinitialize(self) -> None:
        """Deinitialize the device. This function is called only once at the end of the measurement."""
        self.set_local_lockout(False)
        self.measurement_is_running = False

    def configure(self) -> None:
        """Convert and check the GUI values, then configure the device."""
        parameters = self.gui_parameters

        self.sweepmode = parameters.get("SweepMode", "Voltage in V")
        if self.sweepmode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweepmode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)

        self.polarity_mode = parameters.get("Polarity", "Auto")
        fixed_polarity = lookup(POLARITY_MODES, "Polarity", self.polarity_mode)

        compliance = parameters.get("Compliance", "0.004")  # Default 4 mA for 2kV/4mA mode
        try:
            self.compliance = float(compliance)
        except (TypeError, ValueError) as e:
            msg = f"Compliance '{compliance}' is not a number. Enter it in A (voltage mode) or V (current mode)."
            raise ValueError(msg) from e

        self.mode = parameters.get("Mode", "2kV/4mA")
        lookup(self.modes, "Mode", self.mode)

        self.ramp_unit, self.ramp_rate = parse_ramp_rate(parameters.get("Ramp rate", "100 V/s"))

        if fixed_polarity:
            self.set_polarity(fixed_polarity)

        self.configure_compliance()

        # Averaging is not implemented, because the average can only be set for all channels at once and changing the
        # average changes the voltage measurement mode; handle_averaging(average) would set it.
        self.set_voltage_range(self.mode)
        self.handle_ramp_rate(self.ramp_unit, self.ramp_rate)

    def configure_compliance(self) -> None:
        """Configure the compliance limit based on the sweep mode.

        For voltage mode, set the current limit (in this case the current value) to the compliance value
        For current mode, set the voltage limit (in this case the voltage value) to the compliance value
        Sets the set value to 0 to ensure the device does not immediately ramp up.
        """
        if self.sweepmode == "Voltage in V":
            self.set_current_with_confirmation(self.compliance)
            # Start with voltage off to ensure the device does not immediately ramp up
            self.set_voltage_with_confirmation(0)

        # For current mode, set the voltage limit (in this case the voltage value) to the compliance value
        elif self.sweepmode == "Current in A":
            self.set_voltage_with_confirmation(self.compliance)
            # Start with current off to ensure the device does not immediately up
            self.set_current_with_confirmation(0)

    def poweron(self) -> None:
        """Turn on the device when entering a sequencer branch if it was not already used in the previous branch."""
        self.set_output(True)
        self.value_applied_correctly(True, self.voltage_is_on)

    def poweroff(self) -> None:
        """Turn off the device when leaving a sequencer branch."""
        self.set_output(False)

    def apply(self) -> None:
        """'apply' is used to set the new set value that is always available as 'self.value'."""
        try:
            self.value = float(self.value)
        except (TypeError, ValueError) as e:
            msg = f"Value '{self.value}' is not a valid number. Please check the 'Value' or 'Sweep value' input."
            raise ValueError(msg) from e

        self.handle_polarity(self.value)

        if self.sweepmode == "Voltage in V":
            self.set_voltage_with_confirmation(self.value)

        elif self.sweepmode == "Current in A":
            if abs(self.value) < MINIMUM_CURRENT:
                msg = (
                    f"Current value of {self.value} A is too low. For current mode, the driver only supports "
                    f"currents above 20 µA, because setting lower currents changes the voltage ramp rate."
                )
                raise ValueError(msg)

            self.set_current_with_confirmation(self.value)

        else:
            return

        # If compliance is reached, the device will not ramp up to the set value
        if self.is_in_compliance():
            return

        # Timeout of 5s for the device to start a ramp to prevent endless loop in reach()
        timeout_s = 5
        while timeout_s > 0 and not self.is_run_stopped():
            status = self.get_channel_status()

            # Do not check for 'Is On', as the device might still be 'On' from the previous set point
            # Do not distinguish between Sweep Modes, as even in current mode the device might ramp voltage
            if "Is Voltage Ramp" in status or "Is Current Ramp" in status:
                break

            time.sleep(0.1)
            timeout_s -= 0.1
        else:
            debug(
                f"Device did not start ramping in {round(5 - timeout_s)} s to reach {self.value} {self.sweepmode[-1]}. "
                f"Value change compared to previous set value might be too small.",
            )

    def reach(self) -> None:
        """Wait until the device has reached the set value. This function is called after 'apply'.

        The device status will be checked every 100ms until the status does not contain any Ramping and instead contains
        a constant current or voltage message.
        """
        timeout_in_s = 30
        level_reached = False

        while timeout_in_s > 0:
            status = self.get_channel_status()

            if self.sweepmode == "Voltage in V":
                # For voltages <6V the device will not return 'Is Constant Voltage'
                if abs(self.value) <= CONSTANT_VOLTAGE_THRESHOLD:
                    level_reached = "Is Voltage Ramp" not in status
                else:
                    level_reached = "Is Constant Voltage" in status and "Is Voltage Ramp" not in status

            elif self.sweepmode == "Current in A":
                # For currents <0.1% of max current, the device will not return 'Is Constant Current'
                max_current = float(self.mode.split("/")[1].strip("mA"))
                if abs(self.value) <= max_current * 0.001:
                    level_reached = "Is Current Ramp" not in status
                else:
                    level_reached = "Is Constant Current" in status and "Is Current Ramp" not in status

            # if the value is 0, the device will not yield constant current/voltage
            if self.value == 0:
                level_reached = "Is Voltage Ramp" not in status and "Is Current Ramp" not in status

            if not status:
                level_reached = False

            # Check the exit conditions before the timeout to speed up the first loop iteration
            if level_reached or self.is_run_stopped():
                break

            time.sleep(0.1)
            timeout_in_s -= 0.1
        else:
            debug("Device did not reach the set value in 30s. Check if the level is reached.")

    def read_result(self) -> None:
        """Retrieve the measurement results. This function is called after 'reach'."""
        self.measured_voltage = self.get_voltage()
        self.measured_current = self.get_current()

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return [self.measured_voltage, self.measured_current]

    # --- Helpers of the semantic functions ---

    def handle_averaging(self, average: int) -> None:
        """Set the average number and ensure it is set correctly."""
        if average not in AVERAGES:
            msg = f"Average {average} not supported. Average must be one of: {', '.join(map(str, AVERAGES))}."
            raise ValueError(msg)

        self.set_averaging(average)
        set_average = self.get_averaging()
        if average != set_average:
            msg = f"Average {average} was not set correctly, the instrument reports {set_average}."
            raise RuntimeError(msg)

    def handle_polarity(self, value: float) -> None:
        """Verify the polarity of the set value. Optionally, set the polarity automatically based on the set value."""
        self.output_polarity = self.get_output_polarity()
        if value > 0 and self.polarity_mode == "Negative":
            msg = f"Polarity mode is set to negative, the value of {value} can not be reached."
            raise ValueError(msg)

        if value < 0 and self.polarity_mode == "Positive":
            msg = f"Polarity mode is set to positive, the value of {value} can not be reached."
            raise ValueError(msg)

        if self.polarity_mode == "Auto":
            change_polarity = ""
            if value > 0 and self.output_polarity != "p":
                change_polarity = "p"
            elif value < 0 and self.output_polarity != "n":
                change_polarity = "n"

            if change_polarity:
                self.set_polarity(change_polarity)

                # Changing the output polarity resets the Voltage set value
                # For Voltage mode, the set value will be changed in 'apply' after this function call
                # For Current mode, the Voltage set value corresponds to the compliance value, which must be set again
                if self.sweepmode == "Current in A":
                    self.configure_compliance()

    def handle_ramp_rate(self, ramp_unit: str, ramp_rate: float) -> None:
        """Set the ramp rate up and down of voltage (ramp_unit 'V/s') or current ('A/s') and check it.

        Ramp rate in %/s is not supported, as it sets the ramp speed for all channels.
        """
        if ramp_unit == "V/s":
            self.set_voltage_ramp_up_speed(ramp_rate)
            if not self.value_applied_correctly(ramp_rate, self.get_voltage_ramp_up_speed):
                msg = f"Voltage ramp up rate {ramp_rate} V/s was not set. Check if the device supports it."
                raise RuntimeError(msg)

            self.set_voltage_ramp_down_speed(ramp_rate)
            if not self.value_applied_correctly(ramp_rate, self.get_voltage_ramp_down_speed):
                msg = f"Voltage ramp down rate {ramp_rate} V/s was not set. Check if the device supports it."
                raise RuntimeError(msg)

        elif ramp_unit == "A/s":
            self.set_current_ramp_up_speed(ramp_rate)
            if not self.value_applied_correctly(ramp_rate, self.get_current_ramp_up_speed):
                msg = f"Current ramp up rate {ramp_rate} A/s was not set. Check if the device supports it."
                raise RuntimeError(msg)

            self.set_current_ramp_down_speed(ramp_rate)
            if not self.value_applied_correctly(ramp_rate, self.get_current_ramp_down_speed):
                msg = f"Current ramp down rate {ramp_rate} A/s was not set. Check if the device supports it."
                raise RuntimeError(msg)

        else:
            msg = f"Ramp rate unit '{ramp_unit}' is not supported. Use V/s or A/s."
            raise ValueError(msg)

    # check_driver: ignore DC004 - a helper of the semantic functions; set_current is the command
    def set_current_with_confirmation(self, current: float) -> None:
        """Set the current value in A and wait until the device has set the new value."""
        # The firmware does not support setting negative currents, independent of the polarity mode.
        self.set_current(abs(current))
        self.value_applied_correctly(abs(current), self.get_current_set)

    # check_driver: ignore DC004 - a helper of the semantic functions; set_voltage is the command
    def set_voltage_with_confirmation(self, voltage: float) -> None:
        """Set the voltage value in V and wait until the device has set the new value."""
        self.set_voltage(voltage)
        self.value_applied_correctly(voltage, self.get_voltage_set)

    # check_driver: ignore DC004 - a helper of apply(), which depends on the sweep mode chosen in the GUI
    def is_in_compliance(self) -> bool:
        """Check if the device is in compliance, and higher set values cannot be reached."""
        if self.sweepmode == "Voltage in V":
            compliance = self.get_current_set()
            applied_value = self.get_current()
        elif self.sweepmode == "Current in A":
            compliance = self.get_voltage_set()
            applied_value = self.get_voltage()
        else:
            return False

        # If the applied value is larger than 95% of the compliance, it is considered out of compliance
        return abs(applied_value) > abs(compliance) * COMPLIANCE_FRACTION

    def value_applied_correctly(
        self,
        value: float | str | bool,
        getter: Callable[[], float | str | bool],
        timeout_s: float = 5,
    ) -> bool:
        """Wait until the getter function returns the updated value or a timeout is reached."""
        while timeout_s > 0 and not self.is_run_stopped():
            if getter() == value:
                return True
            time.sleep(0.1)
            timeout_s -= 0.1

        return False

    @staticmethod
    def decode_channel_status(status_int: int) -> list[str]:
        """Decode the channel status."""
        status_bits = {
            0: "Is Positive",
            1: "Is Arc",
            2: "Is Input Error",
            3: "Is On",
            4: "Is Voltage Ramp",
            5: "Is Emergency Off",
            6: "Is Constant Current",
            7: "Is Constant Voltage",
            8: "Is Low Current Range",
            9: "Is Arc Number Exceeded",
            10: "Is Current Bounds",
            11: "Is Voltage Bounds",
            12: "Is External Inhibit",
            13: "Is Current Trip",
            14: "Is Current Limit",
            15: "Is Voltage Limit",
            16: "Is Current Ramp",
            17: "Is Current Ramp Up",
            18: "Is Current Ramp Down",
            19: "Is Voltage Ramp Up",
            20: "Is Voltage Ramp Down",
            21: "Is Voltage Bound Upper",
            22: "Is Voltage Bound Lower",
            23: "Reserved",
            24: "Reserved",
            25: "Reserved",
            26: "Is Flashover",
            27: "Is Flashover Number Exceeded",
            28: "Reserved",
            29: "Reserved",
            30: "Reserved",
            31: "Reserved",
        }

        active_statuses = []
        for bit in range(32):
            if (status_int >> bit) & 1:
                desc = status_bits.get(bit, f"Unknown Bit {bit}")
                active_statuses.append(desc)

        return active_statuses

    # --- Transport required by the IsegDevice base class ---

    # check_driver: ignore DC004 - the transport the IsegDevice base class sends every command through
    def write(self, command: str) -> None:
        """Write a command to the device. Handle echo if USB connection is used."""
        self.port.write(command)

        # Handle echo for COM port
        if self.port_string.startswith("COM"):
            echo = self.port.read()
            if echo == "":
                echo = self.port.read()

            if echo != command:
                msg = f"Echo mismatch: expected {command}, got {echo}"
                raise ConnectionError(msg)

    # check_driver: ignore DC004 - the transport the IsegDevice base class sends every command through
    def query(self, command: str) -> str:
        """Send a command to the device and read the response."""
        if not self.port_string.startswith("COM"):
            # Some write commands seem to leave \r\n bytes in the buffer for socket connections
            # Workaround: clear the socket buffer before sending a query command
            # Add a delay to ensure the response to the previous command is fully read
            time.sleep(0.0)
            self.port.clear()
        self.write(command)
        return self.port.read()

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands come from the IsegDevice class of libraries/libs_common/shr.py and act on the channel selected in
    # the GUI field 'Channel'. They are declared here; the commands of shr.py the driver does not use stay callable
    # from scripts but are not offered as commands.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification of the instrument (*IDN?)."""
        return super().get_identification()

    @command
    def clear_event_status(self) -> None:
        """Clear the event status of the instrument (*CLS)."""
        super().clear_event_status()

    @command
    def reset(self) -> None:
        """Reset the instrument (*RST): output off with ramp and voltage setpoint 0 V on all channels."""
        super().reset()

    @command
    def local_lockout(self) -> None:
        """Lock the front panel, so that the instrument can only be controlled remotely (*LLO)."""
        super().local_lockout()

    @command
    def goto_local(self) -> None:
        """Enable the front panel buttons and rotary encoders again (*GTL)."""
        super().goto_local()

    @command(composite=True)
    def set_local_lockout(self, local_lockout: bool) -> None:
        """Lock (True) or release (False) the front panel."""
        if local_lockout:
            self.local_lockout()
        else:
            self.goto_local()

    @command(kind="run")
    def wait_for_operation_complete(self, timeout: Seconds = 5.0) -> None:
        """Wait until the instrument answers *OPC? with 1, at most for the timeout."""
        self.write("*OPC?")
        while not self.is_run_stopped() and timeout > 0:
            ret = self.port.read()
            if ret == "1":
                break
            time.sleep(0.1)
            timeout -= 0.1

    @command
    def voltage_on(self) -> None:
        """Switch the high voltage on with the configured ramp speed."""
        super().voltage_on()

    @command
    def voltage_off(self) -> None:
        """Switch the high voltage off with the configured ramp speed."""
        super().voltage_off()

    @command(composite=True)
    def set_output(self, output: bool) -> None:
        """Switch the high voltage on (True) or off (False) with the configured ramp speed."""
        if output:
            self.voltage_on()
        else:
            self.voltage_off()

    @command(returns=("output",), reads="setpoint")
    def voltage_is_on(self) -> bool:
        """Return whether the high voltage is on."""
        return super().voltage_is_on()

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Set the voltage setpoint."""
        super().set_voltage(voltage)

    @command(returns=("voltage",), reads="setpoint")
    def get_voltage_set(self) -> Volts:
        """Return the voltage setpoint; NaN if no voltage is set."""
        return super().get_voltage_set()

    @command(returns=("voltage",))
    def get_voltage(self) -> Volts:
        """Measure the voltage."""
        return super().get_voltage()

    @command(returns=("voltage_nominal",), reads="state")
    def get_voltage_nominal(self) -> Volts:
        """Return the nominal (maximum) voltage of the channel."""
        return super().get_voltage_nominal()

    @command
    def set_current(self, current: Amperes) -> None:
        """Set the current setpoint."""
        super().set_current(current)

    @command(returns=("current",), reads="setpoint")
    def get_current_set(self) -> Amperes:
        """Return the current setpoint."""
        return super().get_current_set()

    @command(returns=("current",))
    def get_current(self) -> Amperes:
        """Measure the current."""
        return super().get_current()

    @command
    def set_output_polarity(self, output_polarity: Polarity) -> None:
        """Set the output polarity, p (positive) or n (negative); the output must be off."""
        super().set_output_polarity(output_polarity)

    @command(returns=("output_polarity",), reads="setpoint")
    def get_output_polarity(self) -> str:
        """Return the output polarity, p (positive) or n (negative)."""
        return super().get_output_polarity()

    # check_driver: ignore DC010 - the same quantity as set_output_polarity: this is its safe composite
    @command(
        composite=True,
        warnings="Switches the output off while the polarity changes and on again afterwards; the instrument sets "
        "the voltage setpoint to 0 V.",
    )
    def set_polarity(self, output_polarity: Polarity) -> None:
        """Change the output polarity, p (positive) or n (negative), waiting for the voltage to drop below 0.01 %.

        The polarity can only be changed when the output is off and the voltage is <10V. After changing the polarity,
        the device resets the voltage set value to 0V, so the voltage must be set again after changing the polarity.
        """
        if self.get_output_polarity() == output_polarity:
            # Polarity is already set, no need to change it
            return

        # Can only set polarity when the output is off
        turn_on_again = False
        if self.voltage_is_on():
            self.voltage_off()
            turn_on_again = True

        # Wait until the voltage close to 0V
        timeout_s = 10
        voltage_accuracy = self.nominal_voltage * 1e-4  # 0.01% of the nominal voltage, e.g., 0.2V for 2kV
        while abs(self.get_voltage()) > voltage_accuracy and timeout_s > 0:
            if self.is_run_stopped():
                return

            time.sleep(0.1)
            timeout_s -= 0.1

        self.set_output_polarity(output_polarity)
        self.output_polarity = output_polarity
        self.wait_for_operation_complete()

        # Unclear why, but the event status must be cleared or the device will not ramp up again after changing polarity
        self.clear_event_status()

        if not self.value_applied_correctly(self.output_polarity, self.get_output_polarity):
            msg = f"Output polarity '{self.output_polarity}' could not be set."
            raise RuntimeError(msg)

        if turn_on_again:
            # Wait for the device to be ready before turning on the voltage again
            time.sleep(1)
            self.voltage_on()

    @command
    def set_output_mode(self, output_mode: int) -> None:
        """Set the output mode by its number, see get_supported_output_modes; the output must be off."""
        super().set_output_mode(output_mode)

    @command(returns=("output_mode",), reads="setpoint")
    def get_output_mode(self) -> int:
        """Return the number of the output mode; -1 if the channel has no mode."""
        return super().get_output_mode()

    @command(returns=("supported_output_modes",), reads="state")
    def get_supported_output_modes(self) -> list[int]:
        """Return the numbers of the output modes the channel supports."""
        return super().get_supported_output_modes()

    @command(returns=("supported_voltage_modes",), reads="state")
    def get_supported_voltage_modes(self) -> list[float]:
        """Return the voltage ranges in V of the output modes, in the order of get_supported_output_modes."""
        return super().get_supported_voltage_modes()

    @command(returns=("supported_current_modes",), reads="state")
    def get_supported_current_modes(self) -> list[float]:
        """Return the current ranges in A of the output modes, in the order of get_supported_output_modes."""
        return super().get_supported_current_modes()

    @command(
        composite=True,
        warnings="Switches the output off while the output mode changes and on again afterwards.",
    )
    def set_voltage_range(self, voltage_range: str) -> None:
        """Set the output mode by its label, e.g. 2kV/4mA, 4kV/3mA or 6kV/2mA, as offered in the GUI field Mode."""
        supported_modes = self.get_supported_output_modes()
        mode_number = lookup(self.modes, "Mode", voltage_range)

        if mode_number not in supported_modes:
            msg = f"Mode {voltage_range} is not supported. Supported modes are {supported_modes}."
            raise ValueError(msg)

        # Can only set mode when the output is off
        turn_on_again = False
        if self.voltage_is_on():
            self.voltage_off()
            turn_on_again = True

        self.set_output_mode(mode_number)

        if not self.value_applied_correctly(mode_number, self.get_output_mode):
            msg = f"Output mode {mode_number} was not set."
            raise RuntimeError(msg)

        if turn_on_again:
            self.voltage_on()

    @command
    def set_voltage_ramp_up_speed(self, voltage_ramp_up_speed: VoltsPerSecond) -> None:
        """Set the ramp speed of the channel for rising voltages."""
        super().set_voltage_ramp_up_speed(voltage_ramp_up_speed)

    @command(returns=("voltage_ramp_up_speed",), reads="setpoint")
    def get_voltage_ramp_up_speed(self) -> VoltsPerSecond:
        """Return the ramp speed of the channel for rising voltages."""
        return super().get_voltage_ramp_up_speed()

    @command
    def set_voltage_ramp_down_speed(self, voltage_ramp_down_speed: VoltsPerSecond) -> None:
        """Set the ramp speed of the channel for falling voltages."""
        super().set_voltage_ramp_down_speed(voltage_ramp_down_speed)

    @command(returns=("voltage_ramp_down_speed",), reads="setpoint")
    def get_voltage_ramp_down_speed(self) -> VoltsPerSecond:
        """Return the ramp speed of the channel for falling voltages."""
        return super().get_voltage_ramp_down_speed()

    @command
    def set_current_ramp_up_speed(self, current_ramp_up_speed: AmperesPerSecond) -> None:
        """Set the ramp speed of the channel for rising currents."""
        super().set_current_ramp_up_speed(current_ramp_up_speed)

    @command(returns=("current_ramp_up_speed",), reads="setpoint")
    def get_current_ramp_up_speed(self) -> AmperesPerSecond:
        """Return the ramp speed of the channel for rising currents."""
        return super().get_current_ramp_up_speed()

    @command
    def set_current_ramp_down_speed(self, current_ramp_down_speed: AmperesPerSecond) -> None:
        """Set the ramp speed of the channel for falling currents."""
        super().set_current_ramp_down_speed(current_ramp_down_speed)

    @command(returns=("current_ramp_down_speed",), reads="setpoint")
    def get_current_ramp_down_speed(self) -> AmperesPerSecond:
        """Return the ramp speed of the channel for falling currents."""
        return super().get_current_ramp_down_speed()

    @command(returns=("channel_status_register",), reads="state")
    def get_channel_status_register(self) -> str:
        """Return the channel status register as the number the instrument answers."""
        return super().get_channel_status_register()

    @command(returns=("channel_status",), reads="state", composite=True)
    def get_channel_status(self) -> list[str]:
        """Return the names of the flags set in the channel status register, e.g. 'Is On' or 'Is Voltage Ramp'."""
        status = self.get_channel_status_register()
        return self.decode_channel_status(int(status))
