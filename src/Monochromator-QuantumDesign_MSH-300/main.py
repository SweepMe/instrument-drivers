# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.


# Contribution: We like to thank TU Dresden (Toni Bärschneider and Jakob Wolansky) for
# providing the initial version of this driver.

# SweepMe! driver
# * Module: Monochromator
# * Instrument: Quantum Design MSH-300

"""SweepMe! driver for the Quantum Design (former LOT) MSH-300 and MSH-150 monochromators."""

from __future__ import annotations

import ctypes
import os
import pathlib
import sys
from typing import Annotated, Any, Literal

import lotcontrol  # vendored in the libs folder of this driver
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Nanometers = Annotated[float, Unit("nm")]
PortPosition = Literal["Axial", "Lateral"]
Turret = Annotated[int, Selector(), Range(1, None)]
GratingNumber = Annotated[int, Selector(), Range(1, None)]
FilterNumber = Annotated[int, Selector(), Range(1, None)]

SWEEP_MODES: list[str] = ["Wavelength in nm", "Energy in eV", "None"]

# GUI label of the input and output port -> SAMInitialState value of the switchable mirror
PORT_POSITIONS: dict[str, int] = {"Axial": 1, "Lateral": 0}

FILTERS: list[str] = ["1", "2", "3", "4", "5", "6"]
"""Filter wheel positions offered in the GUI; more options come from the driver's config file (section Filter)."""

GRATINGS: list[str] = ["1", "2", "3"]
"""Gratings offered in the GUI; more options come from the driver's config file (section Grating)."""

MIN_SWEEP_WAVELENGTH = 10
"""Lowest sweep value in nm accepted in the sweep mode 'Wavelength in nm'; a smaller one is probably an energy."""

MAX_SWEEP_ENERGY = 100
"""Highest sweep value converted from eV in the sweep mode 'Energy in eV'; a larger one is taken as a wavelength."""

HIGH_WAVELENGTH = 10000.0
"""Switch wavelength in nm that is never reached; used to keep a grating, filter or mirror in place."""

SPEED_OF_LIGHT = 2.99792e8
"""Speed of light in m/s, to convert an energy sweep value to a wavelength."""

PLANCK_CONSTANT = 4.135667e-15
"""Planck constant in eV*s, to convert an energy sweep value to a wavelength."""

PARAMETER_STORE_KEY = "QuantumDesignMSH-300_DLL_LotControl"
"""Key under which the LotControl object is kept between runs, so the monochromator is initialised only once."""

# -----------------------------------------------------------------------------
# DLL tokens of the LotHW library (see libs/lotcontrol/lot_tokens.py)
# -----------------------------------------------------------------------------
# Monochromator attributes
MonochromatorScanDirection = 10
MonochromatorCurrentWL = 11
MonochromatorCurrentGrating = 12
MonochromatorInitialise = 13
MonochromatorModeSwitchNum = 14
MonochromatorModeSwitchState = 15
MonochromatorCanModeSwitch = 16
MonochromatorAutoSelectWavelength = 17
MonochromatorZordSwitchSAM = 18
MonochromatorNumTurrets = 19
MonochromatorCosAlpha = 21

TurretNumGratings = 20

GratingDensity = 30
GratingZord = 31
GratingAlpha = 32
GratingSwitchWL = 33
GratingBlaze = 34

# Filter wheel attributes
FWheelFilter = 100
FWheelPositions = 101
FWheelCurrentPosition = 102

# SAM (switchable mirror) attributes
SAMInitialState = 300
SAMSwitchWL = 301
SAMState = 302
SAMCurrentState = 303
SAMDeflectName = 304
SAMNoDeflectName = 305


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def parse_switch_option(key: str, label: str) -> tuple[list[int], list[float]]:
    """Split a Filter or Grating option into numbers and switch wavelengths.

    '1 <- 500 nm -> 3 <- 1000 nm -> 2' gives ([1, 3, 2], [500.0, 1000.0]), a plain number such as '2' gives ([2], []).
    """
    parts = label.replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
    try:
        numbers = [int(part) for part in parts[::2]]
        wavelengths = [float(part) for part in parts[1::2]]
    except ValueError:
        msg = (
            f"{key} '{label}' cannot be read. Use 'Auto', a single number, or numbers and switch wavelengths such as "
            f"'1 <- 500 nm -> 3 <- 1000 nm -> 2'."
        )
        raise ValueError(msg) from None
    return numbers, wavelengths


class Device(EmptyDevice):
    """Driver for the Quantum Design MSH-300 monochromator, controlled through the LotHW library."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "MSH-300"

        self.variables = ["Wavelength", "Energy", "Filter", "Grating"]
        self.units = ["nm", "eV", "#", "#"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.calibrationsfolder: str = str(self.get_folder("CALIBRATIONS"))

        self.monochromator: Any = None  # lotcontrol.LotControl, created in connect()

        # GUI parameters
        self.gui_parameters: dict[str, Any] = {}
        self.sweep_mode: str = "None"
        self.xml_file: str = ""
        self.wavelength: str = "550"
        self.end_position: str = ""
        self.filter: str = "Auto"
        self.grating: str = "Auto"
        self.input: str = "Axial"
        self.output: str = "Axial"

        # values converted in configure()
        self.end_wavelength: float | None = None

        # instrument properties read in connect() and initialize()
        self.number_turrets: int = 1
        self.number_filters: int = 6
        self.has_input_port: bool = False
        self.has_output_port: bool = False

        # measured values
        self.current_wavelength: float = float("nan")
        self.current_energy: float = float("nan")
        self.current_filter: int = 0
        self.current_grating: int = 0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI parameters with their defaults."""
        del parameters

        filters = list(FILTERS)
        filters += list(self.get_configoptions("Filter").values())

        gratings = list(GRATINGS)
        gratings += list(self.get_configoptions("Grating").values())

        return {
            "SweepMode": list(SWEEP_MODES),
            "EndPosition": "",
            "Input": list(PORT_POSITIONS),
            "Output": list(PORT_POSITIONS),
            "Filter": ["Auto", *filters],
            "Grating": ["Auto", *gratings],
            "Wavelength": "550",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and checks them."""
        self.gui_parameters = parameters

        self.sweep_mode = parameters.get("SweepMode", "None")
        self.xml_file = parameters.get("Port", "")
        self.wavelength = str(parameters.get("Wavelength", "550"))
        self.end_position = str(parameters.get("EndPosition", ""))
        self.filter = str(parameters.get("Filter", "Auto"))
        self.grating = str(parameters.get("Grating", "Auto"))
        self.input = parameters.get("Input", "Axial")
        self.output = parameters.get("Output", "Axial")

    # check_driver: ignore DC004 - a hook of the Monochromator module, lists the .xml configuration files
    def find_ports(self) -> list[str]:
        """Return the .xml configuration files in the public CalibrationFiles folder."""
        # generator of all files including subfolders
        lot_calibration_files = pathlib.Path(self.calibrationsfolder).rglob("*SN*.xml")
        length = len(self.calibrationsfolder) + 1
        ports = [str(f)[length:] for f in lot_calibration_files if f.is_file()]

        if len(ports) == 0:
            self.message_box(
                "No calibration files found!\n\n"
                "Please put the .xml configuration file that came with your monochromator "
                "into the public SweepMe! folder 'CalibrationFiles'. "
                "Files must contain 'SN' to be found. Subfolders are allowed.",
            )
        return ports

    def connect(self) -> None:
        """Load the LotHW library with the configuration file, or reuse the connection of the previous run."""
        dll_name = "LotHW64.dll" if sys.maxsize > 2**32 else "LotHW_stdcall.dll"
        dllpath = str(self.get_folder("SELF")) + os.sep + "libs" + os.sep + dll_name

        self.monochromator = self.restore_parameter(PARAMETER_STORE_KEY)
        if not self.monochromator:
            self.monochromator = lotcontrol.LotControl(
                configuration_file=self.calibrationsfolder + os.sep + self.xml_file,
                dllpath=dllpath,
                verbosity=lotcontrol.ERROR,
            )
            self.store_parameter(PARAMETER_STORE_KEY, self.monochromator)
        else:
            start_wavelength = float(self.wavelength) if self.wavelength != "" else 550.0

            # We build the system model every time to use Auto Filter or Auto Grating, even if "Auto" was not used
            # beforehand. This might lead to longer start times; one could only do it if "Auto" was not used in the
            # previous run.
            self.build_system_model()

            # The monochromator is initialised again only if it cannot move to the start wavelength.
            if self._select_wavelength_status(start_wavelength) != 0:
                self.initialise_monochromator()

        # Possible extension: use get_hardware() to retrieve the list of components and decide then whether sam1, sam2
        # etc. can be used. It answers a dict such as 'mono' of type 'lotMono' with the mono_items 'fwheel' of type
        # 'lotFilterWheel'.

        self.number_turrets = self.get_number_turrets()
        self.number_filters = self.get_number_filters()

    def disconnect(self) -> None:
        """Keep the connection open: closing it would require a new initialisation in the next run."""

    def initialize(self) -> None:
        """Find out whether the monochromator has a switchable input and output port."""
        self.has_input_port = False
        try:
            self.get_input_port()
            self.has_input_port = True
        except lotcontrol.lot_errors.LOT_Invalid_ID:
            pass

        self.has_output_port = False
        try:
            self.get_output_port()
            self.has_output_port = True
        except lotcontrol.lot_errors.LOT_Invalid_ID:
            pass

    def deinitialize(self) -> None:
        """Move to the end position, if one is given."""
        if self.end_wavelength is not None:
            self.set_wavelength(self.end_wavelength)

    def configure(self) -> None:
        """Check the GUI values, set the ports and the switch wavelengths, and move to a fixed wavelength."""
        lookup({mode: mode for mode in SWEEP_MODES}, "SweepMode", self.sweep_mode)
        lookup(PORT_POSITIONS, "Input", self.input)
        lookup(PORT_POSITIONS, "Output", self.output)

        self.end_wavelength = self._end_wavelength()

        grating_switches = self._grating_switch_wavelengths() if self.grating != "Auto" else []
        filter_switches = self._filter_switch_wavelengths() if self.filter != "Auto" else []

        fixed_wavelength = None
        if self.sweep_mode == "None":
            if self.wavelength == "":
                msg = "Please define a constant wavelength if Sweep mode is None."
                raise ValueError(msg)
            fixed_wavelength = round(float(self.wavelength), 3)

        if self.has_input_port:
            self.set_sam1_switch_wavelengths()
            self.set_input_port(self.input)

        if self.has_output_port:
            self.set_sam2_switch_wavelengths()
            self.set_output_port(self.output)

        # write the switch wavelengths of grating and filter to the monochromator
        for turret in range(1, self.number_turrets + 1):
            for grating, switch_wavelength in grating_switches:
                self.set_grating_switch_wavelength(turret, grating, switch_wavelength)

        for filter_number, switch_wavelength in filter_switches:
            self.set_filterwheel_switch_wavelength(filter_number, switch_wavelength)

        if fixed_wavelength is not None:
            self.set_wavelength(fixed_wavelength)

    def unconfigure(self) -> None:
        """Close the shutter."""
        self.close_shutter()

    def apply(self) -> None:
        """Move to the sweep value; grating and filter follow from the wavelength."""
        value = float(self.value)

        if self.sweep_mode == "Wavelength in nm":
            if value < MIN_SWEEP_WAVELENGTH:
                msg = (
                    f"A wavelength in nm is expected, but {value} looks like an energy in eV. Check the sweep mode "
                    f"or use a wavelength of at least 10 nm."
                )
                raise ValueError(msg)
            self.set_wavelength(value)

        elif self.sweep_mode == "Energy in eV":
            if value > MAX_SWEEP_ENERGY:
                # a larger value is taken as a wavelength in nm
                self.set_wavelength(value)
            else:
                # conversion from eV to nm
                self.set_wavelength(round(PLANCK_CONSTANT * SPEED_OF_LIGHT / value * 1e9, 3))

    def measure(self) -> None:
        """Read wavelength, grating and filter position."""
        self.current_wavelength = self.get_wavelength()
        self.current_grating = self.get_grating()
        self.current_filter = self.get_filter()

        if self.current_wavelength > 0.0:
            self.current_energy = 1239.41974 / self.current_wavelength
        else:
            self.current_energy = float("nan")

    def call(self) -> list[float | int]:
        """Return wavelength, energy, filter and grating."""
        return [self.current_wavelength, self.current_energy, self.current_filter, self.current_grating]

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the version of the LotHW library (the library offers no identification of the monochromator)."""
        return str(self.monochromator.version())

    @command
    def build_system_model(self) -> None:
        """Load the configuration file and open the connection to the monochromator, without initialising it."""
        self.monochromator.connect()

    @command
    def initialise_monochromator(self) -> None:
        """Initialise the monochromator: it moves gratings, filter wheel and mirrors to their reference positions."""
        self.monochromator.initialise()

    @command
    def set_input_port(self, input_port: PortPosition) -> None:
        """Set the input port (switchable mirror sam1)."""
        self.monochromator.set("sam1", SAMInitialState, PORT_POSITIONS[input_port])
        self.monochromator.get("sam1", SAMInitialState)  # probably needed to arrive at the new port

    @command(returns=("input_port",), reads="setpoint")
    def get_input_port(self) -> PortPosition:
        """Return the input port (switchable mirror sam1)."""
        position = int(self.monochromator.get("sam1", SAMInitialState))
        return "Axial" if position == PORT_POSITIONS["Axial"] else "Lateral"

    @command
    def set_output_port(self, output_port: PortPosition) -> None:
        """Set the output port (switchable mirror sam2)."""
        self.monochromator.set("sam2", SAMInitialState, PORT_POSITIONS[output_port])
        self.monochromator.get("sam2", SAMInitialState)  # probably needed to arrive at the new port

    @command(returns=("output_port",), reads="setpoint")
    def get_output_port(self) -> PortPosition:
        """Return the output port (switchable mirror sam2)."""
        position = int(self.monochromator.get("sam2", SAMInitialState))
        return "Axial" if position == PORT_POSITIONS["Axial"] else "Lateral"

    @command
    def set_wavelength(self, wavelength: Nanometers) -> None:
        """Move to a wavelength; grating and filter are selected from the switch wavelengths."""
        self.monochromator.select_wavelength(wavelength)

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self) -> Nanometers:
        """Return the current wavelength, checking that all turrets agree."""
        wavelengths = [
            float(self.monochromator.get("mono", MonochromatorCurrentWL, turret * 10 + 1))
            for turret in range(1, self.number_turrets + 1)
        ]
        if not all(wavelength == wavelengths[0] for wavelength in wavelengths):
            msg = f"The turrets are at different wavelengths: {wavelengths} nm."
            raise RuntimeError(msg)
        return wavelengths[0]

    @command(returns=("grating",), reads="state")
    def get_grating(self) -> int:
        """Return the grating in the beam, checking that all turrets agree."""
        gratings = [
            int(self.monochromator.get("mono", MonochromatorCurrentGrating, turret * 10 + 1))
            for turret in range(1, self.number_turrets + 1)
        ]
        if not all(grating == gratings[0] for grating in gratings):
            msg = f"The turrets use different gratings: {gratings}."
            raise RuntimeError(msg)
        return gratings[0]

    @command(composite=True)
    def close_shutter(self) -> None:
        """Close the shutter: move the filter wheel to its last position, which is reserved for the shutter."""
        self.set_filter(self.number_filters)

    @command
    def set_filter(self, filter_position: Annotated[int, Range(1, None)]) -> None:
        """Move the filter wheel to a position."""
        if filter_position > self.number_filters:
            msg = f"Filter wheel position {filter_position} is not valid. Use 1 to {self.number_filters}."
            raise ValueError(msg)
        self.monochromator.set("fwheel", FWheelCurrentPosition, filter_position, 0)

    @command(returns=("filter_position",), reads="setpoint")
    def get_filter(self) -> int:
        """Return the position of the filter wheel."""
        return int(self.monochromator.get("fwheel", FWheelCurrentPosition, 0))

    @command(returns=("number_turrets",), reads="state")
    def get_number_turrets(self) -> int:
        """Return the number of turrets."""
        return int(self.monochromator.get("mono", MonochromatorNumTurrets))

    @command(returns=("number_gratings",), reads="state")
    def get_number_gratings(self) -> int:
        """Return the number of gratings."""
        return int(self.monochromator.get("mono", TurretNumGratings))

    @command(returns=("number_filters",), reads="state")
    def get_number_filters(self) -> int:
        """Return the number of filter wheel positions."""
        return int(self.monochromator.get("fwheel", FWheelPositions, 0))

    @command
    def set_auto_grating(self, auto_grating: bool) -> None:
        """Switch the automatic selection of the grating from the wavelength on or off."""
        self.monochromator.set("mono", MonochromatorAutoSelectWavelength, int(auto_grating), 11)

    @command
    def set_filterwheel_switch_wavelength(
        self,
        filter_number: FilterNumber,
        filter_switch_wavelength: Nanometers,
    ) -> None:
        """Set the wavelength from which on a filter is used; 0 means the filter is not used.

        This does not edit the configuration file.
        """
        self.monochromator.set("fwheel", FWheelFilter, filter_switch_wavelength, filter_number)

    @command
    def set_grating_switch_wavelength(
        self,
        turret: Turret,
        grating: GratingNumber,
        grating_switch_wavelength: Nanometers,
    ) -> None:
        """Set the wavelength from which on a grating of a turret is used.

        This does not edit the configuration file.
        """
        self.monochromator.set("mono", GratingSwitchWL, grating_switch_wavelength, turret * 10 + grating)

    @command
    def set_sam1_switch_wavelengths(self, sam1_switch_wavelength: Nanometers = HIGH_WAVELENGTH) -> None:
        """Set the wavelength at which the input mirror (sam1) switches; the default keeps it in place."""
        self.monochromator.set("sam1", SAMSwitchWL, sam1_switch_wavelength, 1)  # index 1, compare with the xml file

    @command
    def set_sam2_switch_wavelengths(self, sam2_switch_wavelength: Nanometers = HIGH_WAVELENGTH) -> None:
        """Set the wavelength at which the output mirror (sam2) switches; the default keeps it in place."""
        self.monochromator.set("sam2", SAMSwitchWL, sam2_switch_wavelength, 1)  # index 1, compare with the xml file

    # --- Helpers ---

    def _select_wavelength_status(self, wavelength: float) -> int:
        """Try to move to a wavelength and return the status code of the library (0 on success) instead of raising."""
        return self.monochromator.dll.LOT_select_wavelength(ctypes.c_double(wavelength))

    def _end_wavelength(self) -> float | None:
        """Return the EndPosition as a wavelength in nm, or None if it is empty."""
        if self.end_position == "":
            return None
        try:
            return float(self.end_position)
        except ValueError:
            msg = f"EndPosition '{self.end_position}' is not a wavelength in nm. Leave it empty or enter a number."
            raise ValueError(msg) from None

    def _grating_switch_wavelengths(self) -> list[tuple[int, float]]:
        """Return (grating, switch wavelength) pairs of the Grating option, the first grating starting at 0 nm."""
        gratings, wavelengths = parse_switch_option("Grating", self.grating)

        if len(gratings) == 1:
            # Only one grating is used: the others start at a wavelength that is never reached.
            grating = gratings[0]
            if grating not in (1, 2, 3):
                msg = f"Grating {grating} is not valid. Use 1, 2 or 3."
                raise ValueError(msg)
            switch_wavelengths = [0.0] + [0.0] * (grating - 1) + [HIGH_WAVELENGTH] * (3 - grating)
            return list(zip([1, 2, 3], switch_wavelengths, strict=True))

        return list(zip(gratings, [0.0, *wavelengths], strict=False))

    def _filter_switch_wavelengths(self) -> list[tuple[int, float]]:
        """Return (filter, switch wavelength) pairs of the Filter option, the first filter starting at 0 nm.

        Positions with a switch wavelength of 0 are not used, e.g. [0, 400, 600, 700, 800, 0] for open, long pass
        filters and shutter.
        """
        filters, wavelengths = parse_switch_option("Filter", self.filter)

        if len(filters) == 1:
            # Only one filter is used: the filters before it are not used, the ones after it start at a wavelength
            # that is never reached.
            filter_number = filters[0]
            if not 1 <= filter_number <= self.number_filters:
                msg = f"Filter {filter_number} is not valid. Use 1 to {self.number_filters}."
                raise ValueError(msg)
            switch_wavelengths = (
                [0.0] * (filter_number - 1) + [1.0] + [HIGH_WAVELENGTH] * (self.number_filters - filter_number)
            )
            return list(zip(range(1, self.number_filters + 1), switch_wavelengths, strict=True))

        # blank position first, shutter last
        return list(zip(filters, [0.0, *wavelengths, 0.0], strict=False))
