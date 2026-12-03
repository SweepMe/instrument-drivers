# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2023-2026 SweepMe! GmbH (sweep-me.net)
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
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
# * Instrument: LabJack T-series (analog and digital inputs)

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from pysweepme import load_source

main_path = Path(__file__).resolve().parent
driver_name = main_path.name

# Each driver gets a module name that depends on the driver name, so that every LabJack driver imports its own copy
# of the base class, which reduces friction when the drivers carry different versions of it.
Labjack_T_Series_BaseClass = load_source(
    driver_name + ".BaseClass",
    str(main_path / "Labjack_T_Series_BaseClass.py"),
)

ALLOWED_EF_CONFIG_KEYS = ["A", "B", "C", "D", "E", "F", "G"]
TEMPERATURE_UNITS = {0.0: "K", 1.0: "°C", 2.0: "°F"}


def split_pins(pins: str) -> list[str]:
    """Return the pin names of a comma separated text, without spaces and empty entries."""
    names = pins.replace(" ", "").split(",")
    return [name for name in names if name]


def parse_ef_config(ef_config_string: str) -> dict[str, float | None]:
    """Return the extended feature settings of a text like 'A: 100, B: 3, C:' as {key: value}.

    A key without a value is returned with the value None.
    """
    items = ef_config_string.replace(" ", "").split(",")
    if len(items) == 1 and ":" not in items[0]:
        return {}  # an empty text or a single entry without a value is ignored, as before

    ef_config: dict[str, float | None] = {}
    for item in items:
        key, separator, value = item.partition(":")
        if not separator:
            msg = f"The EF config entry '{item}' needs the form 'A: 100', see the description of the driver."
            raise ValueError(msg)
        if key not in ALLOWED_EF_CONFIG_KEYS:
            msg = f"EF config keys must be one of {ALLOWED_EF_CONFIG_KEYS}, not '{key}'."
            raise ValueError(msg)
        try:
            ef_config[key] = float(value) if value else None
        except ValueError as exc:
            msg = f"The value '{value}' of the EF config key {key} is not a number."
            raise ValueError(msg) from exc
    return ef_config


class Device(Labjack_T_Series_BaseClass.LabjackBaseClass):
    """Driver to read the analog and digital inputs of a LabJack T4 or T7 with LJM."""

    def __init__(self) -> None:
        """Define the variables and the attributes that are set by the GUI or during the run."""
        super().__init__()

        self.shortname = "Labjack Tx ADC"  # short name will be shown in the sequencer
        self.variables: list[str] = []
        self.units: list[str] = []
        self.plottype: list[bool] = []
        self.savetype: list[bool] = []

        self.parameters: dict[str, Any] = {}
        self.gui_parameters: dict[str, Any] = {}
        self.analog_in: list[str] = []
        self.digital_in: list[str] = []
        self.adc_ef_mode: Any = None
        self.ef_config: dict[str, float | None] = {}
        self.results = np.array([])

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Digital": None,
            "Digital read pins": "EIO0, FIO4",
            "": None,
            "Analog": None,
            "Analog read pins": "AIN1, AIN2",
            "Extended AIN mode": list(Labjack_T_Series_BaseClass.ljm_constants.ADC_EF_FUNCTIONS.keys()),
            "EF config string": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI values and set the returned variables and units that depend on them."""
        self.gui_parameters = parameters

        port_string = parameters.get("Port", "")  # "T7:SN123456789"
        try:
            serial_number = int(port_string.rsplit(":SN", maxsplit=1)[-1])
        except ValueError:
            serial_number = None
        self.parameters["serial number"] = serial_number

        # SweepMe! reads the variables and units right after a GUI change, so they are set here. A wrong input is not
        # reported here but in configure(), where the whole input is checked.
        ef_functions = Labjack_T_Series_BaseClass.ljm_constants.ADC_EF_FUNCTIONS
        ef_mode = parameters.get("Extended AIN mode", next(iter(ef_functions)))
        adc_ef_mode = ef_functions.get(ef_mode, next(iter(ef_functions.values())))
        analog_in = split_pins(parameters.get("Analog read pins", ""))
        digital_in = split_pins(parameters.get("Digital read pins", ""))

        units = list(adc_ef_mode.units)
        if ef_mode.startswith(("Therm", "RTD")):
            try:
                ef_config = parse_ef_config(parameters.get("EF config string", ""))
            except ValueError:
                ef_config = {}
            temperature_unit = TEMPERATURE_UNITS.get(ef_config.get("A"), "K")
            units = [unit if unit != "K" else temperature_unit for unit in units]

        self.variables = [f"{ch_name} {var}" for ch_name in analog_in for var in adc_ef_mode.return_names]
        self.variables += digital_in
        self.units = [unit for _ch_name in analog_in for unit in units] + [""] * len(digital_in)
        self.plottype = [True] * len(self.variables)
        self.savetype = [True] * len(self.variables)

    def configure(self) -> None:
        """Convert and check the GUI values, then set the pins and the extended features."""
        self._convert_gui_parameters()
        self._check_pins_are_unique()
        self._set_flex_pins()

        self.set_digital_IO(pins_names_inputs=self.digital_in, pin_names_high=[], pin_names_low=[])

        if self.analog_in:
            self.set_adc_extended_function(self.analog_in, self.adc_ef_mode.index)

        # for standard functions skip advanced config
        if self.adc_ef_mode.index == 0:
            return

        config_commands, values = [], []
        for key, item in self.ef_config.items():
            if not item:
                continue
            for ch_name in self.analog_in:
                config_commands += [f"{ch_name}_EF_CONFIG_{key}"]
                values += [float(item)]
        if config_commands:
            self.write_names(commands=config_commands, values=values)

    def measure(self) -> None:
        """Read the analog and digital pins."""
        if self.adc_ef_mode.index == 0:
            self.results = self.read_pins(pin_names=self.analog_in + self.digital_in, auto_switch_to_input=True)
        else:
            abc = self.adc_ef_mode.read_channels  # eg ["A","B"]
            retrieve_commands = [f"{ch_name}_EF_READ_{letter}" for ch_name in self.analog_in for letter in abc]

            analog_results = self.read_names(names_list=retrieve_commands) if retrieve_commands else np.array([])
            digital_results = self.read_pins(pin_names=self.digital_in, auto_switch_to_input=True)
            if any(digital_results):
                digital_results = np.array([int(x) for x in digital_results])
            self.results = np.hstack([analog_results, digital_results])

    def call(self) -> list:
        """Return the values of the analog and digital pins in the order of the variables."""
        return list(self.results)

    def _check_pins_are_unique(self) -> None:
        """Raise an error if a pin is requested as digital and analog input at the same time.

        This is relevant for the flexible pins of the T4, which can have two names.
        """
        digital_pin_names_to_numbers = Labjack_T_Series_BaseClass.ljm_constants.DIO_PINS[self.dev_type]
        pin_names = self.analog_in + self.digital_in
        pin_numbers = [digital_pin_names_to_numbers[pin] for pin in pin_names if pin in digital_pin_names_to_numbers]
        non_unique = {x for x in pin_numbers if pin_numbers.count(x) > 1}
        if non_unique:
            pin_names = [f"pin {k} (index {v})" for k, v in digital_pin_names_to_numbers.items() if v in non_unique]
            msg = f"The following pins are set to both digital and analog: {pin_names}."
            raise ValueError(msg)

    def _convert_gui_parameters(self) -> None:
        """Convert the GUI values to the pins, the extended function and its settings, and check them."""
        parameters = self.gui_parameters

        self.analog_in = split_pins(parameters.get("Analog read pins", ""))
        self.digital_in = split_pins(parameters.get("Digital read pins", ""))

        ef_functions = Labjack_T_Series_BaseClass.ljm_constants.ADC_EF_FUNCTIONS
        ef_mode: str = parameters.get("Extended AIN mode", next(iter(ef_functions)))
        if ef_mode not in ef_functions:
            msg = f"Unknown extended AIN mode '{ef_mode}', please select one of {list(ef_functions)}."
            raise ValueError(msg)
        self.adc_ef_mode = ef_functions[ef_mode]

        t_series_model = self.dev_type or parameters.get("Port", "").split(":SN")[0]
        if ef_mode.startswith("Thermocouple type") and "T7" not in t_series_model:
            msg = "Thermocouple measurements are only available with T7 models."
            raise ValueError(msg)

        if self.adc_ef_mode.index != 0:
            self.ef_config = parse_ef_config(parameters.get("EF config string", ""))
            temperature_unit = self.ef_config.get("A")
            if ef_mode.startswith(("Therm", "RTD")) and temperature_unit not in (None, *TEMPERATURE_UNITS):
                msg = f"EF config A must be 0 (K), 1 (°C) or 2 (°F), not {temperature_unit}."
                raise ValueError(msg)
        else:
            self.ef_config = {}

    def _set_flex_pins(self) -> None:
        """Set the flexible pins of the T4 to analog or digital, depending on how they are used."""
        if self.dev_type != "T4":
            return
        flex_pin_names = Labjack_T_Series_BaseClass.ljm_constants.FLEX_PINS_T4
        flex_analog = [pin_name for pin_name in self.analog_in if pin_name in flex_pin_names]
        flex_digital = [pin_name for pin_name in self.digital_in if pin_name in flex_pin_names]
        if flex_analog:
            self.set_flex_pins_to_analog(flex_analog, set_digital=False)
        if flex_digital:
            self.set_flex_pins_to_analog(flex_digital, set_digital=True)
