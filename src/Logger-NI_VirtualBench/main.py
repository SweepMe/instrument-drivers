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
# * Module: Logger
# * Instrument: NI VirtualBench

"""SweepMe! driver for the digital multimeter of an NI VirtualBench."""

from __future__ import annotations

from typing import Any, Literal

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import error
from pyvirtualbench import PyVirtualBench

MeasurementFunction = Literal["DC voltage", "AC voltage", "DC current", "AC current", "Resistance", "Diode"]

# GUI mode label -> measurement function code of the VirtualBench multimeter (pyvirtualbench DmmFunction)
MEASUREMENT_FUNCTIONS: dict[str, int] = {
    "DC voltage": 0,
    "AC voltage": 1,
    "DC current": 2,
    "AC current": 3,
    "Resistance": 4,
    "Diode": 5,
}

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
    """Driver for the digital multimeter of an NI VirtualBench."""

    def __init__(self) -> None:
        """Initialize the device class and the instrument parameters."""
        super().__init__()

        self.shortname = "VirtualBench"

        self.variables = ["Voltage"]
        self.units = ["V"]
        self.plottype = [True]
        self.savetype = [True]

        # Measurement parameters
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.measurement_function: str = "DC voltage"

        self.virtualbench: Any = None
        self.multimeter: Any = None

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
            "Mode": list(MEASUREMENT_FUNCTIONS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

    def connect(self) -> None:
        """Open the VirtualBench and acquire its digital multimeter."""
        self.virtualbench = PyVirtualBench(self.port_string)
        self.multimeter = self.virtualbench.acquire_digital_multimeter()

    def initialize(self) -> None:
        """Reset the digital multimeter."""
        self.reset()

    def deinitialize(self) -> None:
        """Release the digital multimeter, if connect acquired it."""
        if self.multimeter is not None:
            self.multimeter.release()
            self.multimeter = None

    def configure(self) -> None:
        """Set the measurement function."""
        mode = self.gui_parameters.get("Mode", "DC voltage")
        lookup(MEASUREMENT_FUNCTIONS, "Mode", mode)
        self.measurement_function = mode
        self.set_measurement_function(self.measurement_function)

    def call(self) -> float:
        """Return the measured value."""
        return self.get_measurement()

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command
    def reset(self) -> None:
        """Reset the digital multimeter to its default settings."""
        self.multimeter.reset_instrument()

    @command
    def set_measurement_function(self, measurement_function: MeasurementFunction) -> None:
        """Set the measurement function, with automatic range."""
        self.multimeter.configure_measurement(MEASUREMENT_FUNCTIONS[measurement_function])

    @command(returns=("measurement",))
    def get_measurement(self) -> float:
        """Measure and return the value of the measurement function: V, A, Ohm or V of the diode."""
        return self.multimeter.read()
