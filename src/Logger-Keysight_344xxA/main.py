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
# * Module: Logger
# * Instrument: Keysight 344xxA

"""SweepMe! driver for the Keysight (Agilent, HP) 344xxA digital multimeters."""

from __future__ import annotations

import re
import time  # needed for polling status of sampling on 3441xA instruments
from typing import Annotated, Any, Literal

import numpy as np  # needed for creation of empty time list variable during sampling
from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# What the communication commands take and answer. The text choices use the spelling of the SCPI commands.
Function = Literal[
    "VOLT:DC",
    "VOLT:AC",
    "CURR:DC",
    "CURR:AC",
    "RES",
    "FRES",
    "FREQ",
    "PER",
    "DIOD",
    "CONT",
    "CAP",
    "TEMP",
]
TemperatureUnit = Literal["C", "F", "K"]
TemperatureProbe = Literal["RTD", "FRTD", "THER", "FTH", "TC,E", "TC,J", "TC,K", "TC,N", "TC,R", "TC,T"]
TriggerSource = Literal["IMM", "INT", "EXT"]
TriggerSlope = Literal["POS", "NEG"]
AutoZero = Literal["ON", "ONCE", "OFF"]
SampleSource = Literal["IMM", "TIM"]
# The function whose settings a command changes, e.g. the NPLC of VOLT:DC
FunctionSelector = Annotated[Function, Selector()]
Seconds = Annotated[float, Unit("s")]

# Modes in which NPLC and Auto-Zero cannot be set
MODES_WITHOUT_NPLC = ("Voltage AC", "Current AC", "Frequency", "Period", "Diode", "Continuity", "Capacitance")
MODES_WITHOUT_AUTOZERO = (*MODES_WITHOUT_NPLC, "4W-Resistance")


class Device(EmptyDevice):
    """Driver for the Keysight 344xxA digital multimeters.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Initialize the driver, the modes, ranges and options of the graphical user interface."""
        super().__init__()

        self.shortname = "Keysight344xxA"

        self.port_manager = True
        self.port_types = ["GPIB", "USB", "TCPIP"]

        self.port_properties = {
            "timeout": 6,  # needed for 100 NPLC setting as it needs ~5s to computer under certain circumstances
        }

        # this dictionary connects modes to commands. The modes will be displayed to the user in the field 'Mode'
        self.modes = {
            "Voltage DC": "VOLT:DC",
            "Voltage AC": "VOLT:AC",
            "Current DC": "CURR:DC",
            "Current AC": "CURR:AC",
            "2W-Resistance": "RES",
            "4W-Resistance": "FRES",
            "Frequency": "FREQ",
            "Period": "PER",
            "Diode": "DIOD",
            "Continuity": "CONT",
            "Capacitance": "CAP",
            "Temperature": "TEMP",
        }

        # this dictionary sets the unit of each mode
        self.mode_units = {
            "Voltage DC": "V",
            "Voltage AC": "V",
            "Current DC": "A",
            "Current AC": "A",
            "2W-Resistance": "Ohm",
            "4W-Resistance": "Ohm",
            "Frequency": "Hz",
            "Period": "s",
            "Diode": "V",
            "Continuity": "",
            "Capacitance": "F",
            "Temperature": "deg",
        }

        # range selection depends on mode of operation
        # this nested dictionary takes care of the possible combinations by offering all ranges per mode of operation
        self.ranges = {
            "Voltage DC": {
                "Auto": "AUTO",
                "As is": "",
                "100 mV": "1E-01",
                "1 V": "1",
                "10 V": "10",
                "100 V": "100",
                "1000 V": "1000",
            },
            "Voltage AC": {
                "Auto": "AUTO",
                "As is": "",
                "100 mV": "1E-01",
                "1 V": "1",
                "10 V": "10",
                "100 V": "100",
                "1000 V": "1000",
            },
            "Current DC": {
                "Auto": "AUTO",
                "As is": "",
                "100 uA": "1E-04",
                "1 mA": "1E-03",
                "10 mA": "1E-02",
                "100 mA": "1E-01",
                "1 A": "1",
                "3 A": "3",
            },
            "Current AC": {
                "Auto": "AUTO",
                "As is": "",
                "100 uA": "1E-04",
                "1 mA": "1E-03",
                "10 mA": "1E-02",
                "100 mA": "1E-01",
                "1 A": "1",
                "3 A": "3",
            },
            "2W-Resistance": {
                "Auto": "AUTO",
                "As is": "",
                "100 Ohm": "1E02",
                "1 kOhm": "1E03",
                "10 kOhm": "1E04",
                "100 kOhm": "1E05",
                "1 MOhm": "1E06",
                "10 MOhm": "1E07",
                "100 MOhm": "1E08",
                "1 GOhm": "1E09",
            },
            "4W-Resistance": {
                "Auto": "AUTO",
                "As is": "",
                "100 Ohm": "1E02",
                "1 kOhm": "1E03",
                "10 kOhm": "1E04",
                "100 kOhm": "1E05",
                "1 MOhm": "1E06",
                "10 MOhm": "1E07",
                "100 MOhm": "1E08",
                "1 GOhm": "1E09",
            },
            "Frequency": {
                "Auto": "",
                "As is": "",
                "3 Hz": "3",
                "30 Hz": "3E01",
                "300 Hz": "3E02",
                "3 kHz": "3E03",
                "30 kHz": "3E04",
                "300 kHz": "3E05",
            },
            "Period": {
                "Auto": "",
                "As is": "",
                "336 ns": "336E-9",
                "3.333 us": "3.333E-6",
                "33.333 us": "33.333E-6",
                "333.33 us": "333.33E-6",
                "3.3333 ms": "3.3333E-3",
                "33.333 ms": "33.333E-3",
                "333.33 ms": "333.33E-3",
            },
            "Diode": {
                "Auto": "",
            },
            "Continuity": {
                "Auto": "",
            },
            "Capacitance": {
                "As is": "",
                "Auto": "AUTO",
                "1 nF": "1E-09",
                "10nF": "1E-08",
                "100nF": "1E-07",
                "1uF": "1E-06",
                "10uF": "1E-05",
            },
            "Temperature": {
                "Auto": "",
            },
        }

        # Temperature sensor settings
        self.tempprobes = {
            "2W-RTD": "RTD",
            "4W-RTD": "FRTD",
            "2W-Thermistor": "THER",
            "4W-Thermistor": "FTH",
            "Thermocouple E-Type": "TC,E",
            "Thermocouple J-Type": "TC,J",
            "Thermocouple K-Type": "TC,K",
            "Thermocouple N-Type": "TC,N",
            "Thermocouple R-Type": "TC,R",
            "Thermocouple T-Type": "TC,T",
        }

        self.nplc_types = {
            "0.001 (34411A/34465/34470)": 0.001,
            "0.002 (34411A/34465/34470)": 0.002,
            "0.006 (3441xA/34465/34470)": 0.006,
            "0.02 (344xxA)": 0.02,
            "0.06 (344xxA)": 0.06,
            "0.2 (344xxA)": 0.2,
            "1 (344xxA)": 1,
            "2 (344xxA)": 2,
            "10 (344xxA)": 10,
            "100 (344xxA)": 100,
        }

        # Set in apply_gui_parameters
        self.mode: str = "Voltage DC"
        self.sampling: bool = False
        self.samplingtime: Any = 0.00002
        self.samplecount: Any = 1000
        self.pretrigger: Any = 0
        self.tempunit: str = "C"
        self.tempprobe: str = "2W-RTD"
        self.range: str = "Auto"
        self.nplc: str = "0.02 (344xxA)"
        self.trigsource: str = "IMM"
        self.triglevel: Any = 0.0
        self.trigslope: str = "POS"
        self.trigdelay: Any = 0.0
        self.autozero: str = "On"
        self.display: str = "On"
        self.beep: str = "On"

        # Set during the run
        self.model: str = ""
        self.samplingdata: list[float] = []
        self.timecode: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        mode = parameters.get("Mode", "Voltage DC")
        sampling = parameters.get("Sampling Mode", False)
        trigsource = parameters.get("Trigger Source", "IMM")

        # new_parameters are retrieved in several steps to squeeze in "Sampling Time", Temperature measurement and
        # Trigger options, if required
        new_parameters: dict[str, Any] = {
            "Mode": list(self.modes.keys()),
            "Sampling Mode": False,
        }

        # if sampling mode is activated, additional options for setting the sampling parameters is enabled
        if sampling:
            new_parameters.update(
                {
                    "Sampling Time in s": 0.00002,
                    "Sample Count": 1000,
                    # Pre-Trigger Samples allows for trigger timing corrections on a per-sample base as sampling data
                    # is acquired into a transit storage
                    "Pre-Trigger Samples": 0,
                    " ": None,  # empty field for better structuring of GUI
                },
            )

        # if temperature measurement mode is selected, the additional options for the unit and probe type are added
        if mode == "Temperature":
            new_parameters.update(
                {
                    # Temperature Unit will be used to overwrite placeholder "deg" that is set before in "__init__"
                    "Temperature Unit": ["C", "F", "K"],
                    "Temperature Probe": list(self.tempprobes.keys()),
                },
            )

        # adding additional standard parameters
        new_parameters.update(
            {
                "NPLC": list(self.nplc_types.keys()),
                "Range": list(self.ranges.get(mode, self.ranges["Voltage DC"]).keys()),
                # internal trigger is called IMMediate because triggering is done automatically immediately as soon
                # as possible
                "Trigger Source": ["IMM", "INT", "EXT"],
            },
        )

        # trigger parameters are added depending on the choice of trigger source
        if trigsource == "INT":
            new_parameters.update(
                {
                    # As INT triggering is based on the input signal, the trigger level and slope needs to be set
                    # similar to operating a scope
                    "Trigger Level": 0.00,
                    "Trigger Slope": ["POS", "NEG"],
                },
            )

        # last addition of standard parameters
        new_parameters.update(
            {
                "Trigger Delay in s": 0.000,
                "Auto-Zero": ["On", "Once", "Off"],
                "Display": ["On", "Off"],
                "Beep": ["On", "Off"],
            },
        )

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.mode = parameters.get("Mode", "Voltage DC")

        self.sampling = parameters.get("Sampling Mode", False)
        if self.sampling:
            self.samplingtime = parameters.get("Sampling Time in s", 0.00002)
            self.samplecount = parameters.get("Sample Count", 1000)
            self.pretrigger = parameters.get("Pre-Trigger Samples", 0)

        if self.mode == "Temperature":
            self.tempunit = parameters.get("Temperature Unit", "C")
            self.tempprobe = parameters.get("Temperature Probe", "2W-RTD")

        self.range = parameters.get("Range", "Auto")
        self.nplc = parameters.get("NPLC", "0.02 (344xxA)")

        self.trigsource = parameters.get("Trigger Source", "IMM")
        if self.trigsource == "INT":
            self.triglevel = parameters.get("Trigger Level", 0.00)
            self.trigslope = parameters.get("Trigger Slope", "POS")
        self.trigdelay = parameters.get("Trigger Delay in s", 0.000)

        self.autozero = parameters.get("Auto-Zero", "On")
        self.display = parameters.get("Display", "On")
        self.beep = parameters.get("Beep", "On")

        # here, the variables and units are defined, based on the selection of the user
        # Note: Temperature mode is not available for sampling, so unit handling needs only be taken care of for
        # non-sampling operation
        if self.sampling:
            # in sampling mode, the results are in the form of two lists containing time and measurement values
            # instead of just one variable
            self.variables = ["Time", self.mode]
            self.units = ["s", self.mode_units.get(self.mode, "")]
            self.plottype = [True, True]
            self.savetype = [True, True]
        else:
            # in non-sampling mode, the driver will return just one variable containing one measurement result value
            self.variables = [self.mode]
            # in case temperature is measured, do not use the general unit "deg" from the dictionary within
            # initialization but the one unit chosen via the GUI
            if self.mode == "Temperature":
                self.units = [self.tempunit]
            else:
                # if anything else but temperature is measured, assign unit from dictionary
                self.units = [self.mode_units.get(self.mode, "")]
            self.plottype = [True]
            self.savetype = [True]

    def initialize(self) -> None:
        """Verify the connection and check the capabilities of the instrument, based on the user settings."""
        # once at the beginning of the initialization, STATUS:PRESET is used to reset registers
        self.preset_status()

        # run model identification routine
        self.model = self.get_model()

        self.check_capabilities()

        # clears the event registers in all register groups and the error queue
        self.clear_status()

        # Beep output enable/disable
        self.set_beep(self.beep == "On")

        # setting the chosen unit and probe type for temperature measurement
        if self.mode == "Temperature":
            self.set_temperature_unit(self.tempunit)
            self.set_temperature_probe(self.tempprobes[self.tempprobe])

    def deinitialize(self) -> None:
        """Turn beeper on again."""
        self.set_beep(True)

    def configure(self) -> None:
        """Set the measurement mode, range, speed and trigger settings according to the user settings."""
        function = self.modes[self.mode]
        measurement_range = self.ranges[self.mode][self.range]

        # Set Mode and Range
        if self.model == "34401A":
            # if the model is 34401A, mode and range are set separately; we start with setting the mode
            self.configure_measurement(function, "")
            # setting the range on the 34401A, which is in the SENSE section rather than the CONFIG sections as for
            # all other 344xxA
            if measurement_range == "AUTO":
                # for the 34401A, the range "AUTO" does not exist; instead, "AUTO-Ranging" as a feature is switched
                # ON or OFF
                self.set_autorange(function, True)
            elif measurement_range:
                # "As is" and the modes without ranges leave the range untouched; a manual range switches off
                # AUTO-Ranging automatically
                self.set_range(function, measurement_range)
        else:
            # this measurement mode and range command is understood by all models except the 34401A
            # in case of range setting "As is", the range is simply left empty as defined by the range dictionary
            self.configure_measurement(function, measurement_range)

        # Speed
        if self.mode not in MODES_WITHOUT_NPLC:
            # NPLC only supported in DC Volts, DC Current, 2W- and 4W-Resistance, Temperature
            self.set_nplc(function, self.nplc_types[self.nplc])

        # Trigger
        self.set_trigger_source(self.trigsource)
        # in case we use the internal trigger which depends on a signal level and slope:
        if self.trigsource == "INT":
            # setting signal level of trigger, representing a voltage or current value, depending on active mode
            self.set_trigger_level(float(self.triglevel))
            self.set_trigger_slope(self.trigslope)

        # An empty trigger delay lets the instrument choose the delay itself
        self.set_trigger_delay(None if self.trigdelay == "" else float(self.trigdelay))

        # Auto-Zero only supported in DC Volts, DC Current, 2W-Resistance, Temperature
        # Warning: using Auto-Zero in sampling mode with fast timing settings creates false measurement signals
        if self.mode not in MODES_WITHOUT_AUTOZERO:
            self.set_autozero(function, self.autozero.upper())

        if self.display == "Off":
            self.set_display(False)

        if self.sampling:
            self.configure_sampling()

    def unconfigure(self) -> None:
        """Display ON again if it was switched OFF before."""
        if self.display == "Off":
            self.set_display(True)

    def measure(self) -> None:
        """Trigger a measurement."""
        if self.sampling:
            # triggering of a sampling measurement
            self.initiate()
        else:
            # triggers a new measurement and requests the measurement result value to be put into the output buffer
            self.trigger_reading()

    def call(self) -> list[float] | list[list[float]]:
        """Read the measurement result value(s) from the output buffer and return them as a list.

        In case of sampling, two lists are returned, one for time and one for measurement values.
        """
        if self.sampling:
            samplecount = int(self.samplecount)
            # if sampling function is used, we retrieve readings from instrument memory
            # newer models allow the use of the parameter WAIT to wait until completion if not all samples have
            # accumulated yet
            if self.model in ["34465A", "34470A"]:
                self.samplingdata = self.get_samples(samplecount, wait=True)
            else:
                # for data retrieving on older 3441xA models, a polling routine is needed
                checksampling = 0
                while checksampling < samplecount:
                    if self.is_run_stopped():
                        return [[], []]
                    checksampling = self.get_sample_points()
                    progress = checksampling / samplecount
                    debug(f"Sampling progress: {checksampling} / {samplecount} samples | {progress:.2%}")
                    # polling frequency set via sleep time
                    time.sleep(0.1)
                self.samplingdata = self.get_samples(samplecount, wait=False)

            # generate linear time list with parameters "startpoint", "endpoint", "amount of steps" based on sampling
            # parameters
            self.timecode = np.linspace(
                0,
                (samplecount - 1) * float(self.samplingtime),
                len(self.samplingdata),
                endpoint=True,
                dtype=float,
            ).tolist()

            return [self.timecode, self.samplingdata]

        # here we read the response from the "READ?" request in 'measure' for single measurements
        return [self.read_reading()]

    # Functions that are used by the semantic functions start here

    def check_capabilities(self) -> None:
        """Stop the run if the identified model cannot do what the user has selected."""
        nplc = self.nplc_types[self.nplc]

        if self.sampling:
            self.check_sampling_capabilities()

        if self.model in ["34401A"] and self.mode in ["Temperature", "Capacitance"]:
            # check if an unsupported measurement mode is selected for use with model 34401A
            msg = f"Mode '{self.mode}' is not supported by model {self.model}."
            raise ValueError(msg)

        if (
            self.model in ["34410A", "34411A"]
            and self.mode in ["Temperature"]
            and self.tempprobe.startswith("Thermocouple")
        ):
            # check if thermocouple sensors are selected for operation on 34410A or 34411A
            msg = f"Temperature sensor type '{self.tempprobe}' is not supported by model {self.model}."
            raise ValueError(msg)

        if (self.model in ["34401A", "34460A", "34461A"] and nplc < 0.02) or (  # noqa: PLR2004
            self.model in ["34410A"] and nplc < 0.006  # noqa: PLR2004
        ):
            # check if selected NPLC setting is too fast for some models
            msg = f"Selected NPLC setting is too fast for model {self.model}."
            raise ValueError(msg)

    def check_sampling_capabilities(self) -> None:
        """Stop the run if the identified model cannot sample as selected."""
        nplc = self.nplc_types[self.nplc]
        if self.model in ["34401A", "34460A", "34461A"]:
            # check if sampling is activated for use with an unsupported model
            msg = f"Sampling mode not supported by model {self.model}."
            raise ValueError(msg)
        if self.mode not in ["Voltage DC", "Current DC"]:
            # check if sampling is activated for a non-supported measurement mode
            msg = "Sampling mode restricted to Voltage DC and Current DC."
            raise ValueError(msg)
        if self.model in ["34410A"] and (nplc * 0.02) / float(self.samplingtime) > 0.2:  # noqa: PLR2004
            # check regarding maximum sampling speed for 34410A
            msg = "Requested sampling too fast. Please reduce NPLC or increase sampling time."
            raise ValueError(msg)
        if self.model in ["34411A", "34465A", "34470A"]:
            # check regarding maximum sampling speed for 34411A, 34465A and 34470A
            if (nplc * 0.02) / float(self.samplingtime) > 1:
                msg = "Requested sampling too fast. Please reduce NPLC or increase sampling time."
                raise ValueError(msg)
        elif int(self.pretrigger) != 0:
            # Pre-Trigger is only supported in 34411A, 34465A and 34470A
            msg = "Pre-Trigger Samples are not supported by this model, please set them to 0."
            raise ValueError(msg)

    def configure_sampling(self) -> None:
        """Set up the sampling: source, timer, count, pre-trigger samples and calculations."""
        # Sampling settings;
        # "self.samplecount" samples will be recorded after each "self.samplingtime"
        # while each sample contains a measurement over the time of "self.nplc"
        # where 1 "N"umberof"P"ower"L"ine"C"ycles means 50Hz in Europe = 0.02s
        # defines time as the source for triggering the single sampling events
        self.set_sample_source("TIM")
        self.set_sample_timer(float(self.samplingtime))
        self.set_sample_count(int(self.samplecount))
        # set amount of samples before trigger event to be included in the recording
        if self.model in ["34411A", "34465A", "34470A"]:
            self.set_pretrigger_count(int(self.pretrigger))
        if self.model in ["34465A", "34470A"]:
            self.disable_calculations()

    # Communication commands start here. Some commands are spelled differently on the 34401A and the 3441xA, these
    # select the spelling with the model identified in 'initialize'.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string, e.g. '34410A,MY12345678,2.35-2.35-0.09-46-09'."""
        return self.port.query("*IDN?")

    @command(composite=True, returns=("model",), reads="state")
    def get_model(self) -> str:
        """Return the device model, such as 34410A, 34411A, etc., or 'Unknown Model'.

        idn string can be like '34410A,MY12345678,2.35-2.35-0.09-46-09' or 'HEWLETT-PACKARD,34401A,0,11-1-1'
        """
        match = re.search(r"344\d{2}A", self.get_identification())
        if match:
            return match.group(0)
        return "Unknown Model"

    @command
    def preset_status(self) -> None:
        """Reset the enable registers of the status system (STAT:PRES)."""
        self.port.write("STAT:PRES")

    @command
    def clear_status(self) -> None:
        """Clear the event registers in all register groups and the error queue (*CLS)."""
        self.port.write("*CLS")

    @command
    def set_beep(self, beep: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f"SYST:BEEP:STAT {'ON' if beep else 'OFF'}")

    @command
    def set_temperature_unit(self, temperature_unit: TemperatureUnit) -> None:
        """Set the unit of temperature measurements."""
        self.port.write(f"UNIT:TEMP {temperature_unit}")

    @command
    def set_temperature_probe(self, temperature_probe: TemperatureProbe) -> None:
        """Set the type of the temperature probe."""
        self.port.write(f"TEMP:TRAN:TYPE {temperature_probe}")

    @command
    def configure_measurement(self, function: Function, measurement_range: str) -> None:
        """Select the measurement function and its range, e.g. '10' or 'AUTO'; an empty range keeps the range."""
        if measurement_range:
            self.port.write(f"CONF:{function} {measurement_range}")
        else:
            self.port.write(f"CONF:{function}")

    @command
    def set_autorange(self, function: FunctionSelector, autorange: bool) -> None:
        """Switch the auto range of the measurement function on or off."""
        self.port.write(f"SENSE:{function}:RANG:AUTO {'ON' if autorange else 'OFF'}")

    # check_driver: ignore DC010 - configure_measurement and set_range set the same quantity, the range
    @command
    def set_range(self, function: FunctionSelector, measurement_range: str) -> None:
        """Set a fixed range of the measurement function, e.g. '10'. Switches off the auto range."""
        self.port.write(f"SENSE:{function}:RANG {measurement_range}")

    @command
    def set_nplc(self, function: FunctionSelector, nplc: Annotated[float, Range(0.001, 100)]) -> None:
        """Set the integration time of the measurement function in power line cycles."""
        self.port.write(f":SENS:{function}:NPLC {nplc}")

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the trigger source: immediate, internal (level of the input signal) or external."""
        self.port.write(f"TRIG:SOUR {trigger_source}")

    @command
    def set_trigger_level(self, trigger_level: float) -> None:
        """Set the level of the internal trigger, in the unit of the measurement function."""
        self.port.write(f"TRIG:LEV {trigger_level}")

    @command
    def set_trigger_slope(self, trigger_slope: TriggerSlope) -> None:
        """Set the slope of the internal trigger."""
        self.port.write(f"TRIG:SLOP {trigger_slope}")

    @command
    def set_trigger_delay(self, trigger_delay: Seconds | None) -> None:
        """Set the trigger delay; None sends no value, so that the instrument chooses the delay itself."""
        self.port.write(f"TRIG:DEL {'' if trigger_delay is None else trigger_delay}")

    @command
    def set_autozero(self, function: FunctionSelector, autozero: AutoZero) -> None:
        """Set auto-zero; the 34401A has one setting for all measurement functions."""
        if self.model == "34401A":
            self.port.write(f":SENS:ZERO:AUTO {autozero}")
        else:
            self.port.write(f":SENS:{function}:ZERO:AUTO {autozero}")

    @command
    def set_display(self, display: bool) -> None:
        """Switch the display on or off; both lines of the two-line display of the 34410A and 34411A."""
        state = int(display)
        if self.model.startswith("3441"):
            self.port.write(f":DISP:WIND1:STAT {state}")
            self.port.write(f":DISP:WIND2:STAT {state}")
        else:
            self.port.write(f":DISP:STAT {state}")

    @command
    def set_sample_source(self, sample_source: SampleSource) -> None:
        """Set what starts the samples after the first one: immediately or the sample timer."""
        self.port.write(f"SAMP:SOUR {sample_source}")

    @command
    def set_sample_timer(self, sample_timer: Seconds) -> None:
        """Set the time between two samples."""
        self.port.write(f"SAMP:TIM {sample_timer}")

    @command
    def set_sample_count(self, sample_count: Annotated[int, Range(1, None)]) -> None:
        """Set the number of samples per trigger."""
        self.port.write(f"SAMP:COUN {sample_count}")

    @command
    def set_pretrigger_count(self, pretrigger_count: Annotated[int, Range(0, None)]) -> None:
        """Set the number of samples taken before the trigger (34411A, 34465A, 34470A)."""
        self.port.write(f"SAMP:COUN:PRET {pretrigger_count}")

    @command
    def disable_calculations(self) -> None:
        """Switch off the histogram, the averaging and the trend chart calculations (34465A, 34470A)."""
        # The three settings are sent as one line, as before
        self.port.write(":CALC:TRAN:HIST 0;:CALC:AVER 0;:CALC:TCH 0")

    @command
    def initiate(self) -> None:
        """Start a sampling measurement (INIT); the samples are read with get_samples()."""
        self.port.write("INIT")

    @command
    def trigger_reading(self) -> None:
        """Trigger a measurement with READ?; read_reading() reads its result."""
        self.port.write("READ?")

    @command(returns=("reading",), reads="last")
    def read_reading(self) -> float:
        """Read the result of the measurement triggered by trigger_reading(), in the unit of the function."""
        return float(self.port.read())

    @command(returns=("sample_points",), reads="state")
    def get_sample_points(self) -> int:
        """Return the number of samples in the reading memory."""
        return int(self.port.query("DATA:POIN?"))

    @command(returns=("samples",), reads="last")
    def get_samples(self, sample_count: Annotated[int, Range(1, None)], wait: bool) -> list[float]:
        """Read and remove samples from the reading memory; with wait, until that many samples are there."""
        if wait:
            return [float(i) for i in self.port.query(f"DATA:REMove? {sample_count},WAIT").split(",")]
        return [float(i) for i in self.port.query(f"DATA:REMove? {sample_count}").split(",")]
