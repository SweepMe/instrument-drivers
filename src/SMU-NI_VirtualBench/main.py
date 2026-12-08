# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2021-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: SMU
# * Instrument: NI VirtualBench

"""SweepMe! driver for the power supply of an NI VirtualBench."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pysweepme.commands import Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import error
from pyvirtualbench import PyVirtualBench

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Channel = Annotated[Literal["ps/+6V", "ps/+25V", "ps/-25V"], Selector()]

# GUI channel label -> power supply channel of the VirtualBench
CHANNELS: dict[str, str] = {
    "+6V": "ps/+6V",
    "+25V": "ps/+25V",
    "-25V": "ps/-25V",
}

SWEEP_MODES: list[str] = ["Voltage in V", "Current in A"]

# Current limits of the voltage output in A; a compliance outside is set to the nearest limit with a message
MINIMUM_CURRENT_LIMIT_A = 10e-3
MAXIMUM_CURRENT_LIMIT_A = 1.0

# Properties of the Windows Plug and Play devices that the search for VirtualBench instruments reads
PNP_PROPERTIES = ("DeviceID", "Name", "Service")

NI_VENDOR_ID = "VID_3923"


def find_virtualbench_resources() -> list[str]:
    """Return the VirtualBench resources '<model>-<controller id>' of the NI USB devices that Windows lists."""
    import win32com.client  # noqa: PLC0415 - only the search for instruments needs it

    controllers: dict[str, str] = {}
    models: dict[str, str] = {}

    wbem_services = win32com.client.Dispatch("WbemScripting.SWbemLocator").ConnectServer(".", "root\\cimv2")
    for item in wbem_services.ExecQuery("SELECT * FROM Win32_PnPEntity"):
        properties = {}
        for name in PNP_PROPERTIES:
            value = getattr(item, name, None)
            if value is not None:
                properties[name] = str(value)

        device_id = properties.get("DeviceID", "")
        if "VID" not in device_id or "PID" not in device_id:
            continue
        # e.g. USB\VID_3923&PID_7A2C\<controller id>
        vendor_part, product_part = device_id.split("\\")[1].split("&")[:2]
        vendor_product = vendor_part.split("_")[1] + product_part.split("_")[1]

        if NI_VENDOR_ID in device_id and properties.get("Service") == "usbccgp":
            controllers[vendor_product] = device_id.split("\\")[2]

        name = properties.get("Name", "")
        if "NI VB-" in name and "Interface 1 of 4" in name:
            models[vendor_product] = name.split(" ")[1].replace("-", "")

    return [f"{models[key]}-{controller}" for key, controller in controllers.items() if key in models]


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


class Device(EmptyDevice):
    """Driver for the power supply of an NI VirtualBench."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "VirtualBench"

        self.variables = ["Voltage", "Current", "Voltage, set", "Current, set"]
        self.units = ["V", "A", "V", "A"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweepmode: str = "Voltage in V"
        self.channel: str = "ps/+6V"
        self.protection: float = 100e-6

        self.virtualbench: Any = None
        self.power_supply: Any = None

    def find_ports(self) -> list[str]:
        """Return the VirtualBench instruments connected via USB."""
        try:
            return find_virtualbench_resources()
        except Exception:  # the search must not break the port dialog
            error("Problems with finding NI Virtual Bench. Please contact support@sweep-me.net")
            return []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their default values."""
        return {
            "SweepMode": SWEEP_MODES,
            "Channel": list(CHANNELS),
            "Compliance": 100e-6,
            "RouteOut": ["Front"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.sweepmode = parameters.get("SweepMode", "Voltage in V")

    def connect(self) -> None:
        """Open the VirtualBench and acquire its power supply."""
        self.virtualbench = PyVirtualBench(self.port_string)
        self.power_supply = self.virtualbench.acquire_power_supply()

    def disconnect(self) -> None:
        """Release the power supply, if connect acquired it."""
        if self.power_supply is not None:
            self.power_supply.release()
            self.power_supply = None

    def initialize(self) -> None:
        """Check the GUI parameters, reset the power supply and set the output of the channel to 0."""
        self.convert_gui_parameters(self.gui_parameters)

        if self.sweepmode.startswith("Current"):
            # Sent before the reset as the driver always did; the reset discards it
            self.set_current_output(self.channel, 0.0, self.protection)

        self.reset()
        self.set_output_to_zero()

    def deinitialize(self) -> None:
        """Set the output of the channel to 0."""
        self.set_output_to_zero()

    def poweron(self) -> None:
        """Switch all outputs on."""
        self.set_outputs_enabled(True)

    def poweroff(self) -> None:
        """Switch all outputs off."""
        self.set_outputs_enabled(False)

    def apply(self) -> None:
        """Set the voltage or the current of the sweep value."""
        value = float(self.value)
        self.value = value

        if self.sweepmode.startswith("Voltage"):
            self.set_voltage_output(self.channel, value, self.protection)
        elif self.sweepmode.startswith("Current"):
            self.set_current_output(self.channel, value, self.protection)

    def call(self) -> list[float]:
        """Return the measured voltage and current and the set voltage and current limit."""
        voltage_set, current_set = self.get_voltage_output(self.channel)
        voltage, current = self.get_measurement(self.channel)
        return [voltage, current, voltage_set, current_set]

    # --- Helpers ---

    def convert_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Check and convert the GUI parameters; the compliance of a voltage output is kept within its limits."""
        self.sweepmode = parameters.get("SweepMode", "Voltage in V")
        if self.sweepmode not in SWEEP_MODES:
            msg = f"SweepMode '{self.sweepmode}' is not supported. Choose one of {SWEEP_MODES}."
            raise ValueError(msg)
        self.channel = lookup(CHANNELS, "Channel", parameters.get("Channel", "+6V"))

        compliance = parameters.get("Compliance", 100e-6)
        try:
            self.protection = float(compliance)
        except (TypeError, ValueError):
            msg = f"Compliance must be a number, not '{compliance}'."
            raise ValueError(msg) from None

        if self.sweepmode.startswith("Voltage"):
            if self.protection < MINIMUM_CURRENT_LIMIT_A:
                self.message_box("Minimum compliance is 10e-3 A. Compliance has been changed to this value.")
                self.protection = MINIMUM_CURRENT_LIMIT_A
            if self.protection > MAXIMUM_CURRENT_LIMIT_A:
                self.message_box("Maximum compliance is 1 A. Compliance has been changed to this value.")
                self.protection = MAXIMUM_CURRENT_LIMIT_A

    # check_driver: ignore DC004 - helper of the lifecycle; set_voltage_output/set_current_output are the commands
    def set_output_to_zero(self) -> None:
        """Set the voltage or current of the channel to 0, depending on the sweep mode."""
        if self.sweepmode.startswith("Voltage"):
            self.set_voltage_output(self.channel, 0.0, self.protection)
        elif self.sweepmode.startswith("Current"):
            self.set_current_output(self.channel, 0.0, self.protection)

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def reset(self) -> None:
        """Reset the power supply to its default settings."""
        self.power_supply.reset_instrument()

    @command
    def set_voltage_output(self, channel: Channel, voltage: Volts, current_limit: Amperes) -> None:
        """Set the output of the channel to a voltage with a current limit."""
        self.power_supply.configure_voltage_output(channel, voltage, current_limit)

    @command
    def set_current_output(self, channel: Channel, current: Amperes, voltage_limit: Volts) -> None:
        """Set the output of the channel to a current with a voltage limit."""
        self.power_supply.configure_current_output(channel, current, voltage_limit)

    @command
    def set_outputs_enabled(self, outputs_enabled: bool) -> None:
        """Switch all outputs on or off."""
        self.power_supply.enable_all_outputs(outputs_enabled)

    @command(returns=("voltage", "current_limit"), reads="setpoint")
    def get_voltage_output(self, channel: Channel) -> tuple[float, float]:
        """Return the voltage level and the current limit set for the channel."""
        voltage, current_limit = (setting.value for setting in self.power_supply.query_voltage_output(channel))
        return voltage, current_limit

    @command(returns=("voltage", "current"))
    def get_measurement(self, channel: Channel) -> tuple[float, float]:
        """Measure the voltage and the current of the channel."""
        voltage, current = map(float, self.power_supply.read_output(channel)[0:2])
        return voltage, current
