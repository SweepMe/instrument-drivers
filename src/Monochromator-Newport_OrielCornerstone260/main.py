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
#
# SweepMe! driver
# * Module: Monochromator
# * Instrument: Newport Oriel Cornerstone 260

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Nanometers = Annotated[float, Unit("nm")]
Micrometers = Annotated[int, Unit("µm")]
WavelengthUnit = Literal["NM", "UM", "WN"]
FilterSlot = Literal[1, 2, 3, 4, 5, 6]
GratingSlot = Literal[1, 2, 3]
OutputPort = Literal[1, 2]
Slit = Annotated[Literal[1, 2, 3], Selector()]

SWEEP_MODE_WAVELENGTH = "Wavelength [nm]"
"""The sweep mode in which the sweep value is the wavelength; any other mode uses the fixed GUI wavelength."""

SLIT_AS_IS = "As is"
"""The slit option that leaves the slit untouched."""

SLIT_OPTIONS = ["As is", "3000 (max)", "1500", "6 (min)"]
"""The slit width options of the GUI, in µm; the number before the first space is sent."""

MIN_SLIT_WIDTH = 6
"""Smallest slit width in µm the driver accepts."""

MAX_SLIT_WIDTH = 3000
"""Largest slit width in µm the driver accepts."""

SLIT_TOLERANCE = 6
"""A read-back slit width differing by this many µm or more from the request counts as not set."""

# Output option -> number of the slit in front of that output port (SLIT<n>MICRONS).
# Since 22.05.2020 Axial is slit 2 and Lateral is slit 3; it was the other way round before.
OUTPUT_SLITS: dict[str, int] = {
    "Axial": 2,
    "Lateral": 3,
}

# Output option -> parameter of OUTPORT. Since 29.06.2020 Axial is 2 and Lateral is 1, swapped after a test on the
# instrument, although the manual names the axial port 1 and the lateral port 2.
OUTPUT_PORTS: dict[str, int] = {
    "Axial": 2,
    "Lateral": 1,
}

DEFAULT_FILTERS = ["1", "2", "3", "4", "5", "6"]
"""Filter options without a wavelength dependence; the INI file adds more."""

DEFAULT_GRATINGS = ["1", "2", "3"]
"""Grating options without a wavelength dependence; the INI file adds more."""

COM_PREFIX = "COM"
"""Ports starting with this prefix are RS-232 ports, on which the instrument echoes every statement."""


class Device(EmptyDevice):
    """Driver for the Newport Oriel Cornerstone 260 monochromator (74100 and 74125)."""

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Cornerstone260"

        self.variables = ["Wavelength (set)", "Wavelength (real)", "Filter", "Grating"]
        self.units = ["nm", "nm", "#", "#"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.port_manager = True
        self.port_types = ["COM", "GPIB"]
        self.port_properties = {
            "EOL": "\r\n",
            "timeout": 30,
            "baudrate": 9600,
            "Exception": True,
            "GPIB_EOLwrite": "\r\n",
            "GPIB_EOLread": "\r\n",
            "delay": 0.05,
        }

        # GUI parameters, kept as given
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.sweep_mode: str = SWEEP_MODE_WAVELENGTH
        self.output: str = "Axial"
        self.filter: str = DEFAULT_FILTERS[0]
        self.grating: str = DEFAULT_GRATINGS[0]
        self.slit_input: str = SLIT_AS_IS
        self.slit_output: str = SLIT_AS_IS
        self.wavelength_fixed: str = ""

        # values converted in configure
        self.filter_list: np.ndarray = np.array([1], dtype=int)
        self.filter_wavelengths: np.ndarray = np.array([], dtype=float)
        self.grating_list: np.ndarray = np.array([1], dtype=int)
        self.grating_wavelengths: np.ndarray = np.array([], dtype=float)
        self.slit_input_number: int | None = None
        self.slit_output_number: int | None = None

        # values returned by call
        self.wavelength_to_set: float = float("nan")
        self.current_wavelength: float = float("nan")
        self.current_filter: int | float = float("nan")
        self.current_grating: int | float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields; filter and grating options include those of the INI file in CustomFiles."""
        del parameters
        filters = DEFAULT_FILTERS + list(self.get_configoptions("Filter").values())
        gratings = DEFAULT_GRATINGS + list(self.get_configoptions("Grating").values())

        return {
            # "Reflection (zero order)" and "Slitwidth [µm]" would need an additional fixed wavelength option
            "SweepMode": [SWEEP_MODE_WAVELENGTH],
            "Output": list(OUTPUT_SLITS),
            "Filter": filters,
            "Grating": gratings,
            "SlitOutput": list(SLIT_OPTIONS),
            "SlitInput": list(SLIT_OPTIONS),
            "Wavelength": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; they are converted and checked in configure."""
        self.gui_parameters = parameters
        self.port_string = str(parameters.get("Port", ""))
        self.sweep_mode = parameters.get("SweepMode", SWEEP_MODE_WAVELENGTH)
        self.output = parameters.get("Output", "Axial")
        self.filter = str(parameters.get("Filter", DEFAULT_FILTERS[0]))
        self.grating = str(parameters.get("Grating", DEFAULT_GRATINGS[0]))
        self.slit_input = str(parameters.get("SlitInput", SLIT_AS_IS))
        self.slit_output = str(parameters.get("SlitOutput", SLIT_AS_IS))
        self.wavelength_fixed = parameters.get("Wavelength", "")

        self.variables = ["Wavelength (set)", "Wavelength (real)", "Filter", "Grating"]
        self.units = ["nm", "nm", "#", "#"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

    def initialize(self) -> None:
        """Check the status byte and set the wavelength unit to nm."""
        status_byte = self.get_status_byte()
        if status_byte == "20":
            debug(f"Cornerstone 260 error code: {self.get_error_code()}")

        self.set_units("NM")

    def deinitialize(self) -> None:
        """Stop any motion of the wavelength drive."""
        self.stop_motion()

    def configure(self) -> None:
        """Set slits, output port and shutter, and go to the fixed wavelength outside the wavelength sweep mode."""
        self.slit_input_number = self._convert_slit(self.slit_input, "input")
        self.slit_output_number = self._convert_slit(self.slit_output, "output")

        if self.output not in OUTPUT_PORTS:
            msg = f"Output '{self.output}' is not supported. Choose one of {', '.join(OUTPUT_PORTS)}."
            raise ValueError(msg)

        self.filter_list, self.filter_wavelengths = self._convert_dependence(self.filter, "Filter")
        self.grating_list, self.grating_wavelengths = self._convert_dependence(self.grating, "Grating")

        fixed_wavelength = self._convert_fixed_wavelength()

        if self.slit_input_number is not None:
            self._set_slit_width_and_check(1, self.slit_input_number, "input")

        output_port = OUTPUT_PORTS[self.output]
        self.set_output_port(output_port)
        msg = self._check_read_back("output port", output_port, self.get_output_port)
        if msg:
            raise RuntimeError(msg)

        if self.slit_output_number is not None:
            self._set_slit_width_and_check(OUTPUT_SLITS[self.output], self.slit_output_number, "output")

        self.set_shutter_open(True)
        if not self.is_shutter_open():
            msg = "The shutter did not open."
            raise RuntimeError(msg)

        if fixed_wavelength is not None:
            self.wavelength_to_set = fixed_wavelength
            self._go_to_wavelength(fixed_wavelength)

    def unconfigure(self) -> None:
        """Close the shutter."""
        self.set_shutter_open(False)
        if self.is_shutter_open():
            msg = "The shutter did not close."
            raise RuntimeError(msg)

    def apply(self) -> None:
        """Select filter and grating for the new wavelength and go there."""
        if self.sweep_mode == SWEEP_MODE_WAVELENGTH:
            # the instrument stops communicating if it gets more than three digits after the decimal separator
            self.wavelength_to_set = round(float(self.value), 3)
            self._go_to_wavelength(self.wavelength_to_set)

    def reach(self) -> None:
        """Read wavelength, grating and filter the instrument reports."""
        self.current_wavelength = self.get_wavelength()
        self.current_grating = self.get_grating()
        self.current_filter = self.get_filter()

    def call(self) -> list[float | int]:
        """Return set wavelength, real wavelength, filter and grating."""
        return [self.wavelength_to_set, self.current_wavelength, self.current_filter, self.current_grating]

    # ----------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return model, serial number and firmware version (INFO?)."""
        return self._query("INFO?")

    @command(returns=("status_byte",), reads="state")
    def get_status_byte(self) -> str:
        """Return the status byte as sent ("00" no error, "20" error) and clear it."""
        return self._query("STB?")

    @command(returns=("error_code",), reads="state")
    def get_error_code(self) -> str:
        """Return the code of the last error as sent (0 to 9) and clear it."""
        return self._query("ERROR?")

    @command(warnings="Other units than NM change the unit of set_wavelength and get_wavelength, declared in nm.")
    def set_units(self, units: WavelengthUnit) -> None:
        """Set the wavelength unit: nanometers (NM), micrometers (UM) or wavenumbers (WN)."""
        self._write_statement(f"UNITS {units}")

    @command
    def stop_motion(self) -> None:
        """Stop any motion of the wavelength drive immediately (ABORT)."""
        self._write_statement("ABORT")

    @command
    def set_wavelength(self, wavelength: Nanometers) -> None:
        """Move the wavelength drive to a wavelength, rounded to three digits after the decimal separator."""
        self._write_statement(f"GOWAVE {round(wavelength, 3)}")

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self) -> Nanometers:
        """Return the exact wavelength position of the drive."""
        return float(self._query("WAVE?"))

    @command
    def set_filter(self, filter_slot: FilterSlot) -> None:
        """Move the filter wheel to a filter slot."""
        self._write_statement(f"FILTER {filter_slot}")

    @command(returns=("filter_slot",), reads="setpoint")
    def get_filter(self) -> int:
        """Return the filter slot; 0 means no filter wheel or a wheel out of position."""
        return int(self._query("FILTER?"))

    @command
    def set_grating(self, grating: GratingSlot) -> None:
        """Change to a grating; the drive then stops at the maximum wavelength or zero order of that grating."""
        self._write_statement(f"GRAT {grating}")

    @command(returns=("grating",), reads="setpoint")
    def get_grating(self) -> int:
        """Return the number of the grating in use."""
        return int(self._query("GRAT?").split(",")[0])

    @command
    def set_shutter_open(self, shutter_open: bool) -> None:
        """Open or close the shutter at the input port."""
        self._write_statement("SHUTTER O" if shutter_open else "SHUTTER C")

    @command(returns=("shutter_open",), reads="setpoint")
    def is_shutter_open(self) -> bool:
        """Return whether the shutter is open."""
        return self._query("SHUTTER?").split(",")[0] == "O"

    @command
    def set_output_port(self, output_port: OutputPort) -> None:
        """Move the flip mirror to an output port (OUTPORT)."""
        self._write_statement(f"OUTPORT {output_port}")

    @command(returns=("output_port",), reads="setpoint")
    def get_output_port(self) -> int:
        """Return the output port the flip mirror selects."""
        return int(self._query("OUTPORT?").split(",")[0])

    @command
    def set_slit_width(
        self,
        slit: Slit,
        slit_width: Annotated[Micrometers, Range(MIN_SLIT_WIDTH, MAX_SLIT_WIDTH)],
    ) -> None:
        """Set the width of a motorized slit; the instrument limits it to its own range."""
        self._write_statement(f"SLIT{slit}MICRONS {slit_width}")

    @command(returns=("slit_width",), reads="setpoint")
    def get_slit_width(self, slit: Slit) -> Micrometers:
        """Return the width of a motorized slit; 0 means a problem with the slit."""
        return int(self._query(f"SLIT{slit}MICRONS?"))

    # ----------------------------------------------------------------------------------------------------------------
    # Helpers

    def _write_statement(self, statement: str) -> None:
        """Send a statement and, on RS-232, read back its echo."""
        self.port.write(statement)
        if self.port_string.startswith(COM_PREFIX):
            self.port.read()

    def _query(self, query: str) -> str:
        """Send a query, read back the echo on RS-232 and return the answer."""
        self._write_statement(query)
        return self.port.read()

    def _go_to_wavelength(self, wavelength: float) -> None:
        """Select filter and grating for a wavelength and move there.

        Like the original driver, a filter or grating that does not change does not keep the wavelength from being
        sent; the error is raised afterwards.
        """
        errors = []

        filter_slot = int(self.filter_list[np.sum(self.filter_wavelengths < wavelength)])
        self.set_filter(filter_slot)
        errors.append(self._check_read_back("filter", filter_slot, self.get_filter))

        grating = int(self.grating_list[np.sum(self.grating_wavelengths < wavelength)])
        self.set_grating(grating)
        errors.append(self._check_read_back("grating", grating, self.get_grating))

        self.set_wavelength(wavelength)

        message = " ".join(error for error in errors if error)
        if message:
            raise RuntimeError(message)

    @staticmethod
    def _check_read_back(name: str, requested: int, reader: Callable[[], int]) -> str:
        """Read a setting back and return an error message if it differs from the request, else an empty text."""
        try:
            read_back = reader()
        except ValueError:
            return f"The {name} did not change to {requested}, the instrument sent an invalid answer."
        if read_back != requested:
            return f"The {name} did not change to {requested}, the instrument reports {read_back}."
        return ""

    def _set_slit_width_and_check(self, slit: int, slit_width: int, name: str) -> None:
        """Set a slit width and raise if the slit reports a width outside the tolerance of the requested one."""
        self.set_slit_width(slit, slit_width)
        if abs(slit_width - self.get_slit_width(slit)) >= SLIT_TOLERANCE:
            msg = (
                f"Cannot set the {name} slit width. Please check whether your monochromator has a motorized slit "
                "control and use the option 'As is' if the slit width is controlled manually. Some models support "
                "only 2000 µm as the maximum slit width."
            )
            raise RuntimeError(msg)

    def _convert_fixed_wavelength(self) -> float | None:
        """Return the fixed wavelength in nm, rounded to three digits, or None in the wavelength sweep mode."""
        if self.sweep_mode == SWEEP_MODE_WAVELENGTH:
            return None
        try:
            return round(float(self.wavelength_fixed), 3)
        except ValueError as e:
            msg = f"Wavelength '{self.wavelength_fixed}' is not a number. Enter the wavelength in nm."
            raise ValueError(msg) from e

    @staticmethod
    def _convert_slit(slit_option: str, name: str) -> int | None:
        """Return the slit width in µm of a slit option, or None for 'As is'."""
        if slit_option == SLIT_AS_IS:
            return None
        try:
            slit_width = int(slit_option.split(" ", maxsplit=1)[0])
        except ValueError as e:
            msg = f"The {name} slit width '{slit_option}' is not supported. Choose one of {', '.join(SLIT_OPTIONS)}."
            raise ValueError(msg) from e
        if slit_width < MIN_SLIT_WIDTH or slit_width > MAX_SLIT_WIDTH:
            msg = (
                f"The {name} slit width must be between {MIN_SLIT_WIDTH} µm and {MAX_SLIT_WIDTH} µm, "
                f"not {slit_width} µm."
            )
            raise ValueError(msg)
        return slit_width

    @staticmethod
    def _convert_dependence(option: str, name: str) -> tuple[np.ndarray, np.ndarray]:
        """Split an option such as '1 <- 500 nm -> 2' into the slots and the wavelengths in between."""
        parts = option.replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
        try:
            slots = np.array(parts[::2], dtype=int)
            wavelengths = np.array(parts[1::2], dtype=float)
        except ValueError as e:
            msg = (
                f"{name} '{option}' cannot be read. Use a slot number or the format "
                f"'1 <- 500 nm -> 2 <- 1000 nm -> 3'."
            )
            raise ValueError(msg) from e
        return slots, wavelengths
