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
# Contribution: We like to thank Heliatek GmbH/Dr. Ivan Ramirez for providing the
# initial version of this driver.
#
# SweepMe! driver
# * Module: Monochromator
# * Instrument: Bentham TMc300

"""SweepMe! driver for the Bentham TMc300 monochromator and tunable light source."""

from __future__ import annotations

import ctypes
import os
import pathlib
import struct
import time
from os.path import dirname, join
from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import CommandError, Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

Nanometers = Annotated[float, Unit("nm")]
FilterSlot = Annotated[int, Selector(), Range(1, 6)]
FwheelPosition = Annotated[int, Range(1, 6)]
SamState = Annotated[Literal[1, 2], Selector()]
BiasSource = Annotated[Literal[1, 2], Selector()]

SWEEP_MODES: list[str] = ["Wavelength in nm", "None"]

FILTERS: list[str | int] = ["Auto", 1, 2, 3, 4, 5]
"""Filter options before the filter strings of the config file; 'Auto' uses the filters of the .atr file."""

EXAMPLE_FILTER_STRING = "1 <- 400 nm -> 2 <- 700 nm -> 3 <- 750 nm -> 4 <- 800 nm -> 5"
"""Offered when the config file defines no filter string, to show the format."""

LAMPS: list[str] = ["Xenon <- 600 nm -> Halogen", "Xenon", "Halogen"]
"""Lamp options before the lamp strings of the config file."""

# Lamp option -> wavelength in nm at which the entrance SAM switches from the xenon to the halogen lamp
LAMP_SWITCH_WAVELENGTHS: dict[str, float] = {"Xenon": 2000, "Halogen": 0, "": 600}

# Bias light option -> state of (source 1, source 2); None leaves the bias light as it is
BIAS_LIGHTS: dict[str, tuple[bool, bool] | None] = {
    "None": None,
    "Off": (False, False),
    "Source 1": (True, False),
    "Source 2": (False, True),
    "Source 1+2": (True, True),
}

SAM_NAME = "entrance"
"""Name of the swing-away mirror of the monochromator that selects the lamp."""

ENERGY_WAVELENGTH_PRODUCT = 1239.41974
"""Photon energy in eV times wavelength in nm."""

# DLL tokens used by this driver, taken from libs/DLLTOKEN.TXT that comes with the driver (the full list is there)
MonochromatorCurrentWL = 11
MonochromatorCurrentGrating = 14
FWheelFilter = 100
FWheelCurrentPosition = 102
SAMSwitchWL = 301
SAMCurrentState = 303


def lookup(options: dict[str, Any], key: str, label: str) -> Any:  # noqa: ANN401 - the value type of the dict
    """Return the instrument value of a GUI option, or raise a ValueError naming the allowed options."""
    if label not in options:
        msg = f"{key} '{label}' is not supported. Choose one of {list(options)}."
        raise ValueError(msg)
    return options[label]


def parse_lamp_string(lamp_string: str) -> float:
    """Return the wavelength in nm at which the lamp switches, from a lamp option such as 'Xenon <- 600 nm -> Halogen'.

    Below the wavelength the xenon lamp is used, above it the halogen lamp.
    """
    if lamp_string in LAMP_SWITCH_WAVELENGTHS:
        return LAMP_SWITCH_WAVELENGTHS[lamp_string]
    lamp_readout = lamp_string.replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
    try:
        return float(lamp_readout[1])
    except (IndexError, ValueError) as e:
        msg = f"Lamp '{lamp_string}' is not supported. Use 'Xenon', 'Halogen' or e.g. 'Xenon <- 600 nm -> Halogen'."
        raise ValueError(msg) from e


def parse_filter_string(filter_string: str | int) -> list[tuple[int, float]]:
    """Return (filter position, switch wavelength in nm) pairs from a filter option.

    A single filter position (1 to 5) uses this filter at all wavelengths. A string such as
    '1 <- 400 nm -> 2 <- 700 nm -> 3' uses filter 1 below 400 nm, filter 2 between 400 nm and 700 nm and filter 3 above.
    Each pair is a filter position and the wavelength from which on it is used; unused positions get 0 nm.
    """
    # FW position 6 normally corresponds to the shutter. All FW values need to be overwritten, otherwise those of the
    # loaded .atr file are used. 0 typically signifies "do not use" or "used by default"; the first 0 is used, not the
    # last, so the last 0 needs a tiny value.
    try:
        fixed_filter_position = int(filter_string)
    except ValueError:
        fixed_filter_position = None

    if fixed_filter_position is not None:
        if not 1 <= fixed_filter_position <= 5:  # noqa: PLR2004 - the filter positions of the wheel
            msg = f"Filter {fixed_filter_position} is not supported. Choose a filter from 1 to 5."
            raise ValueError(msg)
        filter_list = [1, 2, 3, 4, 5]
        fwheel_wavelengths: list[float] = (
            [0] * (fixed_filter_position - 1) + [0.1] + [1000000] * (5 - fixed_filter_position)
        )
        return list(zip(filter_list, fwheel_wavelengths, strict=False))

    filter_readout = str(filter_string).replace("<", "").replace(">", "").replace("nm", "").replace(" ", "").split("-")
    try:
        filter_list = list(map(int, filter_readout[::2]))
        fwheel_wavelengths = [0, *map(float, filter_readout[1::2])]
    except ValueError as e:
        msg = (
            f"Filter '{filter_string}' is not supported. Use 'Auto', a filter from 1 to 5, or a string such as "
            f"'{EXAMPLE_FILTER_STRING}'."
        )
        raise ValueError(msg) from e
    for position in filter_list:
        if not 1 <= position <= 6:  # noqa: PLR2004 - the positions of the filter wheel
            msg = f"Filter {position} in '{filter_string}' is not supported. Choose filters from 1 to 6."
            raise ValueError(msg)

    # set missing filter positions to 0 nm
    for i in range(1, 7):
        if i not in filter_list:
            filter_list.insert(i - 1, i)
            fwheel_wavelengths.insert(i - 1, 0)

    # if there are consecutive 0s in the wavelengths, make the last one a small value
    consecutive_zeros = [
        (fwheel_wavelengths[i] == fwheel_wavelengths[i + 1]) & (fwheel_wavelengths[i] == 0)
        for i in range(len(fwheel_wavelengths) - 1)
    ]
    if any(consecutive_zeros):
        last_zero_index = len(consecutive_zeros) - consecutive_zeros[::-1].index(True)
        fwheel_wavelengths[last_zero_index] = 0.1

    return list(zip(filter_list, fwheel_wavelengths, strict=False))


class Device(EmptyDevice):
    """Driver for the Bentham TMc300 monochromator and tunable light source."""

    def __init__(self) -> None:
        """Define the returned variables and the default settings."""
        super().__init__()

        self.shortname = "Bentham-TMc300"

        self.variables = ["Wavelength", "Energy", "Filter", "Grating"]
        self.units = ["nm", "eV", "#", "#"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "Wavelength in nm"
        self.config_file: str = ""
        self.attr_file: str = ""

        # converted in configure
        self.wavelength: float = 550.0
        self.end_position: float = 0.0
        self.sam_switch: float = 600.0
        self.filter_string: str | int = "Auto"
        self.bias_light: str = "None"

        # the bentham library, loaded in connect
        self.dll: Any = None
        self.mono_name: str = ""
        self.fwheel_name: str = ""
        self.bias1: str = "bias_src"
        self.bias2: str = "bias_src2"

        # monochromator settle delay of 100 ms, handed to the library with every wavelength change
        self.settle_delay = ctypes.c_long(100)

    # check_driver: ignore DC004 - a hook of the module: the "Find ports" button lists the .cfg // .atr combinations
    def find_ports(self) -> list[str]:
        """Return all combinations of .cfg and .atr files found in the public folder 'CustomFiles'."""
        dir_ = pathlib.Path(self.get_folder("CUSTOMFILES"))
        length = len(str(dir_)) + 1

        sys_config_files = [str(f)[length:] for f in dir_.rglob("*.cfg") if f.is_file()]
        if len(sys_config_files) == 0:
            self.message_box(
                "No config files (*.cfg) found in the public SweepMe! folder 'CustomFiles'. "
                "Please copy the files shipped with your monochromator to this folder.",
            )

        sys_attr_files = [str(f)[length:] for f in dir_.rglob("*.atr") if f.is_file()]
        if len(sys_attr_files) == 0:
            self.message_box(
                "No attribute files (*.atr) found in the public SweepMe! folder 'CustomFiles'. "
                "Please copy the files shipped with your monochromator to this folder.",
            )

        return [f"{x} // {y}" for x in sys_config_files for y in sys_attr_files]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields; filter and lamp strings of the config file in 'CustomFiles' are added."""
        del parameters
        filters = list(FILTERS)
        filters += list(self.get_configoptions("Filter").values())
        if len(filters) <= len(FILTERS):
            # no filter strings in the config file: show an example of the format
            filters.append(EXAMPLE_FILTER_STRING)

        lamps = list(LAMPS)
        lamps += list(self.get_configoptions("Lamp").values())

        return {
            "SweepMode": SWEEP_MODES,
            "EndPosition": "",
            "Filter": filters,
            "Lamp": lamps,
            "Wavelength": 550,
            "BiasLight": list(BIAS_LIGHTS),
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters and find the .cfg and .atr files; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "Wavelength in nm")

        # the paths are handed to the library as text: os.path keeps them as they were
        try:
            cfg_file, attr_file = parameters.get("Port", "").split(" // ")
        except ValueError:
            self.config_file = ""
            self.attr_file = ""
        else:
            self.config_file = os.path.join(self.get_folder("CUSTOMFILES"), cfg_file)  # noqa: PTH118
            self.attr_file = os.path.join(self.get_folder("CUSTOMFILES"), attr_file)  # noqa: PTH118

    def connect(self) -> None:
        """Load the Bentham library and build the system model from the .cfg and .atr files, if not done yet."""
        if not pathlib.Path(self.config_file).is_file():
            msg = (
                f"Bentham TMc300 config file '{self.config_file}' not found. Please put the .cfg file into the public "
                "SweepMe! folder 'CustomFiles' and select it as port."
            )
            raise FileNotFoundError(msg)

        # get the names of the system components from the cfg file
        self._build_system_cfg()

        libs = pathlib.Path(__file__).resolve().parent / "libs"
        python_bits = struct.calcsize("P") * 8
        if python_bits == 64:  # noqa: PLR2004 - 64 bit Python
            self.dll = ctypes.WinDLL(str(libs / "benhw64.dll"))
        elif python_bits == 32:  # noqa: PLR2004 - 32 bit Python
            self.dll = ctypes.WinDLL(str(libs / "IEEE_32M.dll"))
            self.dll = ctypes.WinDLL(str(libs / "benhw32_stdcall.dll"))
        else:
            msg = f"Unexpected Python architecture with {python_bits} bit: the Bentham library needs 32 or 64 bit."
            raise OSError(msg)

        # a monochromator that answers a wavelength is already configured
        if self.get_wavelength() < 0:
            self.build_system_model(self.config_file)
            self.load_setup(self.attr_file)
            self.initialise_system()

        self.save_setup(join(dirname(self.attr_file), "debug_setup_atstart.atr"))  # noqa: PTH118, PTH120

    def initialize(self) -> None:
        """Park the monochromator if it is not configured yet; this is needed before any wavelength is set."""
        if self.get_wavelength() < 0:
            self.park()

    def deinitialize(self) -> None:
        """Go to the end position, if one is given."""
        if self.end_position != 0:
            self.goto_wavelength(self.end_position)

    def configure(self) -> None:
        """Convert and check the GUI values, then set filters, lamp switching and bias light."""
        parameters = self.gui_parameters

        # older Monochromator module versions do not support bias light
        if "BiasLight" not in parameters:
            msg = "The Monochromator module is out of date. Please update it to use this driver."
            raise RuntimeError(msg)

        try:
            self.wavelength = float(parameters.get("Wavelength", 550))
        except (TypeError, ValueError) as e:
            msg = f"Wavelength must be a number in nm, not '{parameters.get('Wavelength')}'."
            raise ValueError(msg) from e

        end_position = parameters.get("EndPosition", "")
        if end_position == "":
            self.end_position = 0.0
        else:
            try:
                self.end_position = float(end_position)
            except (TypeError, ValueError) as e:
                msg = f"End position must be a wavelength in nm or empty, not '{end_position}'."
                raise ValueError(msg) from e

        self.sam_switch = parse_lamp_string(parameters.get("Lamp", LAMPS[0]))
        self.filter_string = parameters.get("Filter", "Auto")
        if self.filter_string != "Auto":
            parse_filter_string(self.filter_string)  # raises on a filter string that cannot be used
        self.bias_light = parameters.get("BiasLight", "None")
        bias_light_states = lookup(BIAS_LIGHTS, "BiasLight", self.bias_light)

        # Auto uses the default filters of the .atr file
        if self.filter_string != "Auto":
            self.set_fwheel_switch_wlns(str(self.filter_string))

        # xenon lamp from 0 nm, halogen lamp from the switch wavelength (only in memory, the .atr file is not changed)
        self.set_sam_switch_wavelength(1, 0)
        self.set_sam_switch_wavelength(2, self.sam_switch)

        if bias_light_states is not None:
            self.set_bias_light(1, bias_light_states[0])
            self.set_bias_light(2, bias_light_states[1])

        if self.sweepmode != "Wavelength in nm":
            self.goto_wavelength(self.wavelength)

    def apply(self) -> None:
        """Go to the new wavelength."""
        if self.sweepmode == "Wavelength in nm":
            self.goto_wavelength(float(self.value))

    def call(self) -> tuple[float, float, int, int]:
        """Return wavelength, energy, filter and grating."""
        curr_wln = self.get_wavelength()
        curr_grating = self.get_grating_pos()
        curr_filter = self.get_fwheel_pos()

        energy = ENERGY_WAVELENGTH_PRODUCT / curr_wln if curr_wln > 0.0 else float("nan")

        return curr_wln, energy, curr_filter, curr_grating

    # --- Communication commands, used e.g. by the SweepMe! Instrument Control ---
    #
    # The commands call the Bentham library loaded in connect.

    @command(kind="run")
    def build_system_model(self, config_file: str) -> None:
        """Build the system model of the Bentham library from a .cfg file."""
        buffer = ctypes.create_string_buffer(128)
        error_code = self.dll.BI_build_system_model(self._cpointer(config_file), buffer)
        if error_code != 0:
            msg = f"Bentham TMc300: unable to build the system model from '{config_file}'."
            raise CommandError(msg, code=error_code)

    @command(kind="run")
    def load_setup(self, attribute_file: str) -> None:
        """Load the setup of the system from an .atr file."""
        error_code = self.dll.BI_load_setup(self._cpointer(attribute_file))
        if error_code != 0:
            msg = f"Bentham TMc300: unable to load the setup from '{attribute_file}'."
            raise CommandError(msg, code=error_code)

    @command
    def initialise_system(self) -> None:
        """Initialise the hardware of the system model."""
        error_code = self.dll.BI_initialise()
        if error_code != 0:
            msg = "Bentham TMc300: unable to initialise the system."
            raise CommandError(msg, code=error_code)

    @command(kind="run")
    def save_setup(self, file_path: str) -> None:
        """Save the setup in memory to an .atr file."""
        self.dll.BI_save_setup(self._cpointer(file_path))

    @command
    def park(self) -> None:
        """Park the monochromator."""
        self.dll.BI_park()

    @command
    def close_shutter(self) -> None:
        """Close the shutter."""
        self.dll.BI_close_shutter()

    @command
    def set_wavelength(self, wavelength: Nanometers) -> None:
        """Go to a wavelength in nm; gratings, filters and lamp follow the setup in memory."""
        error_code = self.dll.BI_select_wavelength(ctypes.c_double(float(wavelength)), ctypes.byref(self.settle_delay))
        if error_code != 0:
            msg = f"Bentham TMc300: go to wavelength {wavelength:.2f} nm failed."
            raise CommandError(msg, code=error_code)

    @command(returns=("wavelength",), reads="setpoint")
    def get_wavelength(self) -> Nanometers:
        """Return the current wavelength in nm, or -1 if the monochromator is not configured."""
        return float(self._bi_get(self.mono_name, MonochromatorCurrentWL, 0))

    @command(returns=("grating",), reads="state")
    def get_grating_pos(self) -> int:
        """Return the grating in use."""
        return int(self._bi_get(self.mono_name, MonochromatorCurrentGrating, 0))

    @command
    def set_fwheel_pos(self, fwheel_position: FwheelPosition) -> None:
        """Move the filter wheel to a position."""
        self.dll.BI_set(self._cpointer(self.fwheel_name), FWheelCurrentPosition, 1, ctypes.c_double(fwheel_position))

    @command(returns=("fwheel_position",), reads="setpoint")
    def get_fwheel_pos(self) -> int:
        """Return the position of the filter wheel."""
        return int(self._bi_get(self.fwheel_name, FWheelCurrentPosition, 0))

    @command
    def set_filter_switch_wavelength(self, filter_slot: FilterSlot, filter_switch_wavelength: Nanometers) -> None:
        """Set the wavelength in nm from which on a filter is used (in memory, the .atr file is not changed)."""
        self.dll.BI_set(
            self._cpointer(self.fwheel_name),
            FWheelFilter,
            filter_slot,
            ctypes.c_double(filter_switch_wavelength),
        )

    @command
    def set_sam_switch_wavelength(self, sam_state: SamState, sam_switch_wavelength: Nanometers) -> None:
        """Set the wavelength in nm from which on the lamp switching mirror takes a state (1 xenon, 2 halogen)."""
        self.dll.BI_set(self._cpointer(SAM_NAME), SAMSwitchWL, sam_state, ctypes.c_double(sam_switch_wavelength))

    @command
    def set_bias_light(self, source: BiasSource, bias_light: bool) -> None:
        """Switch a bias light source on or off."""
        bias_light_name = self.bias1 if source == 1 else self.bias2
        error_code = self.dll.BI_set(
            self._cpointer(bias_light_name),
            SAMCurrentState,
            0,
            ctypes.c_double(float(bias_light)),
        )
        if error_code < 0:
            msg = f"Bentham TMc300: could not switch bias light source {source}."
            raise CommandError(msg, code=error_code)

    @command(composite=True)
    def set_fwheel_switch_wlns(self, filter_string: str) -> None:
        """Set the filter switch wavelengths from a string such as '1 <- 400 nm -> 2 <- 700 nm -> 3', or one filter."""
        for filter_slot, filter_switch_wavelength in parse_filter_string(filter_string):
            self.set_filter_switch_wavelength(filter_slot, filter_switch_wavelength)
        self.save_setup(join(dirname(self.attr_file), "debug_setup_SetFwheelPos.atr"))  # noqa: PTH118, PTH120

    @command(composite=True)
    def goto_wavelength(self, wavelength: Nanometers) -> None:
        """Go to a wavelength in nm and wait for lamp, grating and filter changes; -1 closes the shutter."""
        if wavelength == -1:
            self.close_shutter()
            return

        prev_filter = self.get_fwheel_pos()
        prev_grating = self.get_grating_pos()

        self.set_wavelength(wavelength)

        if wavelength == self.sam_switch:
            time.sleep(5.5)  # let the lamp switching mirror settle

        new_grating = self.get_grating_pos()
        if new_grating != prev_grating:
            # the library does not wait after grating changes
            time.sleep(0.8)

        new_filter = self.get_fwheel_pos()
        if new_filter != prev_filter:
            # the library does not wait after filter changes
            time.sleep(2.0)
            if new_filter - prev_filter != 1:
                # more time if the wheel moves by several positions
                time.sleep(0.5 * abs(new_filter - prev_filter))
        time.sleep(0.1)

    # --- Helpers ---

    @staticmethod
    def _cpointer(text: str) -> ctypes.c_char_p:
        """Encode a text for the Bentham library."""
        return ctypes.c_char_p(text.encode("ascii"))

    def _build_system_cfg(self) -> None:
        """Read the names of the monochromator and the filter wheel from the .cfg file."""
        # The file declares the handles of the system components in two columns (e.g. TM300 -> mono). Bentham systems
        # can have any number of monochromators, filter wheels, ...; the first of each is used.
        cfg_data = np.loadtxt(self.config_file, dtype=str, usecols=[0, 1])
        components = cfg_data[:, 0]
        fwheel_idx = np.where(np.char.startswith(components, "FW"))
        mono_idx = np.where(np.char.startswith(components, "TM300"))

        if len(fwheel_idx[0]) == 0:
            msg = f"The Bentham config file '{self.config_file}' has no filter wheel (FW...)."
            raise ValueError(msg)
        if len(mono_idx[0]) == 0:
            msg = f"The Bentham config file '{self.config_file}' has no monochromator (TM300...)."
            raise ValueError(msg)

        self.mono_name = cfg_data[mono_idx, 1][0, 0]
        self.fwheel_name = cfg_data[fwheel_idx, 1][0, 0]

    def _bi_get(self, hardware_id: str, token: int, index: int) -> float:
        """Return an attribute of a system component, or -1 if the library reports an error."""
        val = ctypes.c_double(0)
        error_code = self.dll.BI_get(self._cpointer(hardware_id), int(token), index, ctypes.byref(val))
        if (error_code < 0) or (str(val).find("-1") >= 0):
            debug(f"Bentham TMc300 error for token {token}: {val} {error_code}")
            return -1  # val may still exist and be nonsense
        return val.value
