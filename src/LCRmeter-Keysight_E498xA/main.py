# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2024-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: LCRmeter
# * Instrument: Keysight LCRmeter E498xA

from __future__ import annotations

from typing import Annotated, Any, Literal

import numpy as np
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Millivolts = Annotated[float, Unit("mV")]
Milliamperes = Annotated[float, Unit("mA")]
Hertz = Annotated[float, Unit("Hz")]
Seconds = Annotated[float, Unit("s")]
Meters = Annotated[int, Unit("m")]
Average = Annotated[int, Range(1, 256)]

# the impedance parameters the instrument measures
ImpedanceFunction = Literal["RX", "CPD", "CPG", "CSRS"]
# the integration time of a measurement
Integration = Literal["Short", "Medium", "Long"]
TriggerSource = Literal["BUS", "INT", "EXT"]
# the page shown on the display; the list sweep only works on the LIST page
DisplayPage = Literal["MEAS", "LIST"]
# SEQ: one trigger measures all points of the list; STEP: one trigger measures one point
ListMode = Literal["SEQ", "STEP"]
BiasMode = Literal["VOLT", "CURR"]

INTEGRATIONS = {"Short": "SHOR", "Medium": "MED", "Long": "LONG"}
TRIGGER_SOURCES = {"Software": "BUS", "Internal": "INT", "External": "EXT"}
MAXIMUM_LIST_VALUES = 201
MINIMUM_STEP_DELAY = 100e-6
MAXIMUM_STEP_DELAY = 999

# operating mode: first and second variable and their units
OPERATING_MODE_VARIABLES = {
    "R-X": (["R", "X"], ["Ohm", "Ohm"]),
    "Cp-D": (["Cp", "D"], ["F", ""]),
    "Cp-Gp": (["Cp", "Gp"], ["F", "S"]),
    "Cs-Rs": (["Cs", "Rs"], ["F", "Ohm"]),
}


class Device(EmptyDevice):
    """Driver class for Keysight E498xA LCRmeter."""

    def __init__(self) -> None:
        """Initialize driver parameter."""
        super().__init__()

        self.shortname = "E489xA"

        self.port_manager = True
        self.port_types = ["USB", "GPIB", "TCPIP"]
        self.port_properties = {
            "timeout": 200,  # longer timeout when using older devices
        }

        # Parameters to restore the users device setting
        self.commands_to_restore = [
            "FUNC:IMP",  # Operating mode
            "FUNC:IMP:RANG:AUTO",  # Auto range on/off
            "DISP:LINE",  # Display line
            "APER",  # average
            "FREQ",  # Frequency
            "AMPL:ALC",  # Automatic level control
            "CORR:LENG",  # Correction length
            "FUNC:IMP:RANG",  # Range value -> must be last and
        ]
        self.vals_to_restore: dict = {}

        self.gui_parameters: dict[str, Any] = {}
        self.sweepmode: str = "None"
        self.stepmode: str = "None"

        self.sweepmode_commands = {
            "None": "None",
            "Frequency in Hz": "FREQ",
            "Voltage bias in V": "BIAS:VOLT",
            "Current bias in A": "BIAS:CURR",
            "Voltage RMS in V": "VOLT",
        }

        # Bias
        self.bias_modes_variables = {"VOLT": "Voltage bias", "CURR": "Current bias"}
        self.bias_modes_units = {"VOLT": "V", "CURR": "A"}
        self.bias_mode: BiasMode = "VOLT"
        self.bias_type: str = ""  # GUI Input string
        self.bias_value: float = 0

        self.rms_type: str = ""
        self.rms_value: float = 0.0

        self.alc: str = "Off"
        self.integration: str = "Short"
        self.average: int = 1
        self.frequency: float = 1000.0
        self.trigger_type: str = "Software"

        # Operating mode
        self.operating_modes = {
            "R-X": "RX",
            "Cp-D": "CPD",
            "Cp-Gp": "CPG",
            "Cs-Rs": "CSRS",
        }
        self.operating_mode: str = "R-X"

        # List Mode
        self.use_list_sweep: bool = False
        self.list_sweep_values: np.ndarray = np.array([])

        self.list_sweep_holdtime: float = 0.0  # currently unused
        self.list_sweep_delay_time: float = 0.0

        # Measured values
        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.value_1: float | list[float] = 0.0
        self.value_2: float | list[float] = 0.0
        self.measured_frequency: float | list[float] = 0.0
        self.bias: float | list[float] = 0.0
        self.time_stamps: list[float] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "Average": ["1", "2", "4", "8", "16", "32", "64"],
            "SweepMode": list(self.sweepmode_commands),
            "StepMode": list(self.sweepmode_commands),
            "ValueTypeRMS": ["Voltage RMS in V:", "Current RMS in A:"],
            "ValueRMS": 0.02,
            "ValueTypeBias": ["Voltage bias in V:", "Current bias in A:"],
            "ValueBias": 0.0,
            "Frequency": 1000.0,
            "OperatingMode": list(self.operating_modes),
            "ALC": ["Off", "On"],
            "Integration": ["Short", "Medium", "Long"],
            "Trigger": ["Software", "Internal", "External"],
            # List Mode
            "ListSweepCheck": True,
            "ListSweepType": ["Sweep", "Custom"],
            "ListSweepCustomValues": "",
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": ["Step width:", "Points (lin.):", "Points (log.):"],
            "ListSweepStepPointsValue": 0.1,
            "ListSweepDual": False,
            "ListSweepDelaytime": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user settings and set the variables; configure() converts and checks the values."""
        self.gui_parameters = parameters
        self.sweepmode = parameters.get("SweepMode", "None")
        self.stepmode = parameters.get("StepMode", "None")
        self.rms_type = parameters.get("ValueTypeRMS", "Voltage RMS in V:")
        self.bias_type = parameters.get("ValueTypeBias", "Voltage bias in V:")
        self.alc = parameters.get("ALC", "Off")
        self.integration = parameters.get("Integration", "Short")
        self.operating_mode = parameters.get("OperatingMode", "R-X")
        self.trigger_type = parameters.get("Trigger", "Software")

        self.handle_bias_mode()
        self.handle_operating_mode(self.operating_mode)

        # List Mode
        self.use_list_sweep = parameters.get("SweepValue", "None") == "List sweep"
        if self.use_list_sweep:
            # Add time stamps to return values
            self.variables.append("Time stamp")
            self.units.append("s")
            self.plottype.append(True)
            self.savetype.append(True)

    def handle_bias_mode(self) -> None:
        """Choose the bias mode from sweepmode, stepmode, or ValueTypeBias."""
        if self.sweepmode.startswith("Voltage"):
            self.bias_mode = "VOLT"
        elif self.sweepmode.startswith("Current"):
            self.bias_mode = "CURR"

        elif self.stepmode.startswith("Voltage"):
            self.bias_mode = "VOLT"
        elif self.stepmode.startswith("Current"):
            self.bias_mode = "CURR"

        elif self.bias_type.startswith("Voltage"):
            self.bias_mode = "VOLT"
        elif self.bias_type.startswith("Current"):
            self.bias_mode = "CURR"

        else:
            self.bias_mode = "VOLT"

    def handle_operating_mode(self, mode: str) -> None:
        """Set the return variables and units for the chosen operating mode."""
        variables, units = OPERATING_MODE_VARIABLES.get(mode, OPERATING_MODE_VARIABLES["R-X"])
        self.variables = [*variables, "Frequency", self.bias_modes_variables[self.bias_mode]]
        self.units = [*units, "Hz", self.bias_modes_units[self.bias_mode]]
        self.plottype = [True, True, True, True]  # True to plot data
        self.savetype = [True, True, True, True]  # True to save data

    def handle_list_sweep_parameter(self, parameter: dict) -> None:
        """Read out the list sweep parameters and create self.list_sweep_values."""
        list_sweep_type = parameter.get("ListSweepType", "Sweep")

        if list_sweep_type == "Sweep":
            # Create the list sweep values
            start = float(parameter.get("ListSweepStart", 0.0))
            end = float(parameter.get("ListSweepEnd", 1.0))

            step_points_type = parameter.get("ListSweepStepPointsType", "Step width:")
            step_points_value = float(parameter.get("ListSweepStepPointsValue", 0.1))

            if step_points_type.startswith("Step width"):
                list_sweep_values = np.arange(start, end, step_points_value)
                # include end value
                self.list_sweep_values = np.append(list_sweep_values, end)

            elif step_points_type.startswith("Points (lin.)"):
                self.list_sweep_values = np.linspace(start, end, int(step_points_value))

            elif step_points_type.startswith("Points (log.)"):
                self.list_sweep_values = np.logspace(np.log10(start), np.log10(end), int(step_points_value))

            else:
                msg = f"Unknown step points type: {step_points_type}"
                raise ValueError(msg)

        elif list_sweep_type == "Custom":
            custom_values = parameter.get("ListSweepCustomValues", "")
            if custom_values == "":
                self.list_sweep_values = np.array([])
            else:
                # Remove leading and trailing commas
                custom_values = custom_values.strip(",")

                self.list_sweep_values = np.array([float(value) for value in custom_values.split(",")])

        else:
            msg = f"Unknown list sweep type: {list_sweep_type}"
            raise ValueError(msg)

        # Add the returning values in reverse order to the list
        if parameter.get("ListSweepDual", False):
            self.list_sweep_values = np.append(self.list_sweep_values, self.list_sweep_values[::-1])

        # Delay time
        delay_time = parameter.get("ListSweepDelaytime", 0.0)
        self.list_sweep_delay_time = 0.0 if delay_time == "" else float(delay_time)

        if 0 < self.list_sweep_delay_time < MINIMUM_STEP_DELAY:
            msg = f"Invalid delay time of {self.list_sweep_delay_time}. The delay time must be greater than 100us."
            raise ValueError(msg)

    def initialize(self) -> None:
        """Store the user's device setting and clear the status."""
        self.vals_to_restore = {cmd: self._query_setting(cmd) for cmd in self.commands_to_restore}

        # no reset anymore as the device starts with an oscillator amplitude of 1V which
        # can influence sensitive devices.
        self.clear_status()

    def deinitialize(self) -> None:
        """Restore the user's device setting."""
        for cmd in self.commands_to_restore:
            self._write_setting(cmd, self.vals_to_restore[cmd])

    def configure(self) -> None:
        """Check and convert the user settings and configure the device with them."""
        self.rms_value = float(self.gui_parameters.get("ValueRMS", 0.02))
        self.bias_value = float(self.gui_parameters.get("ValueBias", 0.0))
        self.average = int(self.gui_parameters.get("Average", 1))
        self.frequency = float(self.gui_parameters.get("Frequency", 1000.0))
        for name, value, options in [
            ("Integration", self.integration, INTEGRATIONS),
            ("OperatingMode", self.operating_mode, self.operating_modes),
            ("ALC", self.alc, ["Off", "On"]),
        ]:
            if value not in options:
                msg = f"{name} '{value}' is not supported. Use one of {list(options)}."
                raise ValueError(msg)
        if self.use_list_sweep:
            self.handle_list_sweep_parameter(self.gui_parameters)

        self.set_integration(self.integration, self.average)

        # No Cable correction
        self.set_cable_length(0)

        self.set_alc(self.alc == "On")

        # Set the operating mode
        self.set_impedance_function(self.operating_modes[self.operating_mode])
        self.set_autorange(True)

        # Standard frequency
        self.set_frequency(self.frequency)

        # Standard bias
        if self.bias_mode == "VOLT":
            self.set_bias_voltage(self.bias_value)
        else:
            self.set_bias_current(self.bias_value)

        # Oscillator signal
        if self.rms_type.startswith("Voltage RMS"):
            self.set_voltage(self.rms_value * 1000.0)
        elif self.rms_type.startswith("Current RMS"):
            self.set_current(self.rms_value * 1000.0)

        # default will be internal trigger, i.e. continuous trigger
        self.set_trigger_source(TRIGGER_SOURCES.get(self.trigger_type, "INT"))

        if self.use_list_sweep:
            # Show the list page to enable the list mode
            self.set_display_page("LIST")
            self.set_list_mode("SEQ")
            self.clear_list_timestamps()
            self.set_step_delay(self.list_sweep_delay_time)
        else:
            # Set the display page to measurement in case a list sweep was used before
            self.set_display_page("MEAS")

        # Automatically wait for trigger. With continuous initiation off, INIT:IMM would be needed before every
        # trigger to set the device into 'wait-for-trigger' state
        self.set_continuous_initiation(True)

    def unconfigure(self) -> None:
        """Turn off bias, amplitude control, and trigger."""
        self.abort_measurement()

        self.set_bias_voltage(0.0)
        self.set_alc(False)  # it is overwritten by the user setting in deinitialize
        self.set_voltage(20)

        self.set_trigger_source("INT")
        self.set_continuous_initiation(True)

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Apply changes of the list sweep values or delay time during the run (parameter syntax)."""
        if "ListSweepCustomValues" in keys or "ListSweepDelaytime" in keys:
            self.handle_list_sweep_parameter(parameters)
            self.set_step_delay(self.list_sweep_delay_time)

    def poweron(self) -> None:
        """Switch on the DC bias."""
        self.set_bias_output(True)

    def poweroff(self) -> None:
        """Switch off the DC bias."""
        self.set_bias_output(False)

    def apply(self) -> None:
        """Set the device to the sweep and/or step value."""
        if self.sweepmode != "None" and not self.use_list_sweep:
            sweep_value = float(self.value)
            self.handle_set_value(self.sweepmode, sweep_value)

        if self.stepmode != "None":
            step_value = float(self.stepvalue)
            self.handle_set_value(self.stepmode, step_value)

    def handle_set_value(self, mode: str, value: float) -> None:
        """Set value for sweep or step mode."""
        if mode.startswith("Voltage bias"):
            self.set_bias_voltage(value)
        elif mode.startswith("Current bias"):
            self.set_bias_current(value)
        elif mode.startswith("Voltage RMS"):
            self.set_voltage(value * 1000.0)
        elif mode.startswith("Current RMS"):
            self.set_current(value * 1000.0)
        elif mode.startswith("Frequency"):
            self.set_frequency(value)

    def measure(self) -> None:
        """Start the measurement."""
        if self.use_list_sweep:
            if self.sweepmode.startswith("Frequency"):
                self.list_sweep_frequency(self.list_sweep_values.tolist())

            elif self.sweepmode.startswith("Voltage bias"):
                self.list_sweep_bias_voltage(self.list_sweep_values.tolist())

            elif self.sweepmode.startswith("Current bias"):
                self.list_sweep_bias_current(self.list_sweep_values.tolist())

            elif self.sweepmode.startswith("Voltage RMS in V"):
                self.list_sweep_ac_voltage(self.list_sweep_values.tolist())

        if self.trigger_type == "Software":
            # only in case of Software trigger as it will be otherwise created internally or externally
            self.trigger()

        # wait until the last operation is completed; actually needed if the trigger is set to TRIG:SOUR INT,
        # otherwise there will be missing data
        self.wait_for_operation_complete()

    def request_result(self) -> None:
        """Request the measured values for R+X (depending on measurement mode), F, and bias."""
        if self.use_list_sweep:
            # Request measured values and list sweep values
            # The device cannot handle more than two requests for list values.
            # Therefore, time stamps and bias are requested in the read_results step
            self.request_list_results(self.sweepmode_commands[self.sweepmode])
        else:
            # Request measured values, frequency, and bias
            self.request_results(self.bias_mode)

    def read_result(self) -> None:
        """Read the measured values for R+X (depending on measurement mode), F, and bias."""
        answer = self.read_results()
        if self.use_list_sweep:
            # Measured Values R+X
            value_list = answer[0].split(",")
            reshaped_values = np.array(value_list).reshape(-1, 4)
            self.value_1 = reshaped_values[:, 0].astype(float).tolist()
            self.value_2 = reshaped_values[:, 1].astype(float).tolist()

            # List Sweep Values
            if self.sweepmode.startswith("Frequency"):
                self.measured_frequency = [float(frequency) for frequency in answer[1].split(",")]
                self.bias = self.get_bias_voltage()
            else:
                self.bias = [float(bias) for bias in answer[1].split(",")]
                # Frequency must be returned as list to enable post-processing
                self.measured_frequency = [self.get_frequency()] * len(self.value_1)

            self.time_stamps = self.get_list_timestamps()

        else:
            self.value_1, self.value_2 = map(float, answer[0].split(",")[0:2])
            self.measured_frequency = float(answer[1])
            self.bias = float(answer[2])

    def call(self) -> list:
        """Return measured values for R+X (depending on measurement mode), F, and bias."""
        if self.use_list_sweep:
            return [self.value_1, self.value_2, self.measured_frequency, self.bias, self.time_stamps]
        return [self.value_1, self.value_2, self.measured_frequency, self.bias]

    # --- Helpers ---

    def _query_setting(self, setting: str) -> str:
        """Return the current value of a setting, e.g. FREQ, to restore it at the end of the run."""
        return self.port.query(setting + "?")

    def _write_setting(self, setting: str, value: str) -> None:
        """Restore a setting with the value returned by _query_setting."""
        self.port.write(setting + " " + value)

    @staticmethod
    def create_value_string(values: list[float]) -> str:
        """Create a string of values."""
        if len(values) > MAXIMUM_LIST_VALUES:
            msg = (
                f"Number of values for list mode too high ({len(values)}). The device supports a maximum of "
                f"{MAXIMUM_LIST_VALUES}."
            )
            raise ValueError(msg)

        return ",".join([f"{value:1.5e}" for value in values])

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return self.port.query("*IDN?")

    @command(kind="run")
    def clear_status(self) -> None:
        """Clear the status registers and the error queue."""
        self.port.write("*CLS")

    @command
    def set_integration(self, integration: Integration, average: Average) -> None:
        """Set the integration time and the number of averaged measurements."""
        self.port.write(f"APER {INTEGRATIONS[integration]},{average}")

    @command
    def set_cable_length(self, cable_length: Meters) -> None:
        """Set the cable length of the cable correction: 0, 1, 2 or 4 m."""
        self.port.write(f"CORR:LENG {cable_length}M")

    @command
    def set_alc(self, alc: bool) -> None:
        """Switch the automatic level control of the oscillator on or off."""
        self.port.write(f"AMPL:ALC {'ON' if alc else 'OFF'}")

    @command
    def set_impedance_function(self, impedance_function: ImpedanceFunction) -> None:
        """Set the measured impedance parameters."""
        self.port.write(f"FUNC:IMP {impedance_function}")

    @command
    def set_autorange(self, autorange: bool) -> None:
        """Switch the automatic impedance range on or off."""
        self.port.write(f"FUNC:IMP:RANG:AUTO {'ON' if autorange else 'OFF'}")

    @command
    def set_bias_voltage(self, bias_voltage: Volts) -> None:
        """Set the bias voltage of the device in V."""
        self.port.write(f"BIAS:VOLT {bias_voltage:1.5e}V")

    @command(returns=("bias_voltage",), reads="setpoint")
    def get_bias_voltage(self) -> float:
        """Return the bias voltage in V."""
        return float(self.port.query("BIAS:VOLT?"))

    @command
    def set_bias_current(self, bias_current: Amperes) -> None:
        """Set the bias current of the device in A."""
        self.port.write(f"BIAS:CURR {bias_current:1.5e}A")

    @command
    def set_bias_output(self, bias_output: bool) -> None:
        """Switch the DC bias on or off."""
        self.port.write(f"BIAS:STAT {int(bias_output)}")

    @command
    def set_voltage(self, voltage: Millivolts) -> None:
        """Set the RMS voltage of the oscillator in mV."""
        self.port.write(f"VOLT {voltage} MV")

    @command
    def set_current(self, current: Milliamperes) -> None:
        """Set the RMS current of the oscillator in mA."""
        self.port.write(f"CURR {current} MA")

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the frequency of the device in Hz."""
        self.port.write(f"FREQ {frequency:1.5e}HZ")

    @command(returns=("frequency",), reads="setpoint")
    def get_frequency(self) -> float:
        """Return the frequency in Hz."""
        return float(self.port.query("FREQ?"))

    @command
    def set_trigger_source(self, trigger_source: TriggerSource) -> None:
        """Set the trigger source: BUS (software), INT (internal, continuous) or EXT (external)."""
        self.port.write(f"TRIG:SOUR {trigger_source}")

    @command
    def set_continuous_initiation(self, continuous_initiation: bool) -> None:
        """Set whether the trigger system waits for the next trigger again after a measurement."""
        self.port.write(f"INIT:CONT {'ON' if continuous_initiation else 'OFF'}")

    @command(kind="run")
    def trigger(self) -> None:
        """Trigger a measurement (with trigger source BUS)."""
        self.port.write("TRIG:IMM")

    @command(kind="run")
    def abort_measurement(self) -> None:
        """Abort a running measurement."""
        self.port.write("ABOR")

    @command(kind="run")
    def wait_for_operation_complete(self) -> None:
        """Wait until the last operation is completed (*OPC?)."""
        self.port.query("*OPC?")

    @command
    def set_display_page(self, display_page: DisplayPage) -> None:
        """Set the page shown on the display; the list sweep only works on the LIST page."""
        self.port.write(f"DISP:PAGE {display_page}")

    @command
    def set_list_mode(self, list_mode: ListMode) -> None:
        """Set the list sweep mode: SEQ (one trigger measures all points) or STEP (one trigger per point).

        The SweepMe! step mode already measures one point per trigger, so the driver uses SEQ.
        """
        self.port.write(f"LIST:MODE {list_mode}")

    @command(kind="run")
    def clear_list_timestamps(self) -> None:
        """Clear the time stamps of the list sweep."""
        self.port.write("LIST:SEQ:TST:CLE")

    @command(returns=("time_stamps",), reads="state")
    def get_list_timestamps(self) -> list[float]:
        """Return the time stamps of the list sweep in s."""
        return [float(time_stamp) for time_stamp in self.port.query("LIST:SEQ:TST:DATA?").split(",")]

    @command
    def set_step_delay(self, step_delay: Seconds) -> None:
        """Set the delay that the device waits after switching to a list point before it measures (hold time).

        Note: The device also enables setting a trigger delay time, which is the time between the trigger and setting
        of the next value.
        """
        if 0 < step_delay < MINIMUM_STEP_DELAY or step_delay > MAXIMUM_STEP_DELAY:
            msg = f"Invalid delay time of {step_delay}. The delay time must be 0 or between 100 µs and 999 s."
            raise ValueError(msg)

        self.port.write(f"TRIG:DEL {step_delay}")

    @command
    def list_sweep_bias_current(self, bias_currents: list[float]) -> None:
        """Create a list sweep for bias current in A."""
        self.port.write(f"LIST:BIAS:CURR {self.create_value_string(bias_currents)}A")

    @command
    def list_sweep_bias_voltage(self, bias_voltages: list[float]) -> None:
        """Create a list sweep for bias voltage in V."""
        self.port.write(f"LIST:BIAS:VOLT {self.create_value_string(bias_voltages)}V")

    @command
    def list_sweep_frequency(self, frequencies: list[float]) -> None:
        """Create a list sweep for frequency in Hz."""
        self.port.write(f"LIST:FREQ {self.create_value_string(frequencies)}")

    @command
    def list_sweep_ac_voltage(self, ac_voltages: list[float]) -> None:
        """Create a list sweep for the oscillator voltage."""
        self.port.write(f"LIST:VOLT {self.create_value_string(ac_voltages)}")

    @command
    def list_sweep_current(self, ac_currents: list[float]) -> None:
        """Create a list sweep for the oscillator current."""
        self.port.write(f"LIST:CURR {self.create_value_string(ac_currents)}")

    @command
    def list_sweep_dc_source(self, dc_source_voltages: list[float]) -> None:
        """Create a list sweep for the voltage of the DC source."""
        self.port.write(f"LIST:DCS:VOLT {self.create_value_string(dc_source_voltages)}")

    @command(kind="run")
    def request_list_results(self, list_parameter: str) -> None:
        """Request the measured values and the values of a list parameter, e.g. FREQ or BIAS:VOLT."""
        self.port.write(f"FETC?;LIST:{list_parameter}?")

    @command(kind="run")
    def request_results(self, bias_mode: BiasMode) -> None:
        """Request the measured values, the frequency and the bias voltage or current."""
        self.port.write(f"FETC?;FREQ?;BIAS:{bias_mode}?")

    @command(returns=("answers",), reads="last")
    def read_results(self) -> list[str]:
        """Read the answers of the last request, one string per requested quantity."""
        return self.port.read().split(";")
