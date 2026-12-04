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
# * Module: LCRmeter
# * Instrument: Zurich Instruments MFIA

from __future__ import annotations

import time
from typing import Annotated, Any

import numpy as np
import zhinst.core as zhinst_core
from pysweepme import debug, error
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Hertz = Annotated[float, Unit("Hz")]
Volts = Annotated[float, Unit("V")]
Seconds = Annotated[float, Unit("s")]

API_LEVEL = 6  # LabOne API level the driver was developed on

# Sources that can supply the DC bias across the device under test, see doc/description.md
BIAS_INTERNAL = "Internal"  # internal bias source of the instrument, nodes /imps/0/bias/*
BIAS_AUX_OUTPUT = "Aux Output (cable to Aux In 1)"  # DC level of an Auxiliary Output, added to the Signal Output
BIAS_EXTERNAL = "External"  # bias is supplied by another instrument, this driver does not change any bias node
BIAS_SOURCES = [BIAS_INTERNAL, BIAS_AUX_OUTPUT, BIAS_EXTERNAL]

AUX_OUTPUTS = ["1", "2", "3", "4"]

# GUI label -> value of the node /system/impedance/precision; the label with a trailing space is the old spelling
INTEGRATIONS = {
    "Short -> medium precision": 0,
    "Medium -> high precision": 1,
    "Long -> very high precision": 2,
    "Medium -> high precision ": 1,
}

# GUI label -> value of the node /imps/0/mode
OPERATING_MODES = {"4-Terminal": 0, "2-Terminal": 1}


class Device(EmptyDevice):
    """Driver for the Zurich Instruments MFIA impedance analyzer, using the LabOne API."""

    def __init__(self) -> None:
        """Set the return values and the default parameters."""
        super().__init__()

        self.shortname = "MFIA"

        self.variables = ["R", "X", "Frequency", "Voltage bias"]
        self.units = ["Ohm", "Ohm", "Hz", "V"]
        self.plottype = [True, True, True, True]
        self.savetype = [True, True, True, True]

        self.timeout_autorange = 20.0  # in s
        self.sampling_rate = 10.0  # in 1/s

        self.daq: zhinst_core.ziDAQServer | None = None
        self.devID = ""
        self.polling_topic = ""
        self.curr_index = 0
        self.volt_index = 0
        self.time_constant = 0.0

        # GUI parameters
        self.sweepmode = "None"
        self.stepmode = "None"
        self.value_type_rms = "Voltage RMS in V:"
        self.value_rms_string = "0.02"
        self.value_type_bias = "Voltage bias in V:"
        self.value_bias_string = "0.0"
        self.bias_source = BIAS_INTERNAL
        self.aux_output_string = "1"
        self.frequency_string = "1000.0"
        self.operating_mode_string = "4-Terminal"
        self.average_string = "1"
        self.integration_string = "Short -> medium precision"

        # converted in configure
        self.value_rms = 0.02
        self.value_bias = 0.0
        self.aux_output_index = 0  # zero-based index of the Auxiliary Output used as bias source
        self.frequency = 1000.0
        self.operating_mode = 0
        self.average = 1
        self.precision = 0

        # measured values
        self.R = float("nan")
        self.X = float("nan")
        self.F = float("nan")
        self.Bias = float("nan")

    def find_ports(self) -> list[str]:
        """Return the IDs of all devices the LabOne Data Server can reach. USB needs the LabOne driver."""
        dev_explorer = zhinst_core.ziDiscovery()
        return dev_explorer.findAll()

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002 - fields are fixed
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["None", "Frequency in Hz", "Voltage bias in V", "Current bias in A"],
            "StepMode": ["None", "Frequency in Hz", "Voltage bias in V", "Current bias in A"],
            "ValueTypeRMS": ["Voltage RMS in V:", "Current RMS in A:"],
            "ValueRMS": 0.02,
            "ValueTypeBias": ["Voltage bias in V:", "Current bias in A:"],
            "ValueBias": 0.0,
            "BiasSource": BIAS_SOURCES,
            "BiasAuxOutput": AUX_OUTPUTS,
            "Frequency": 1000.0,
            "OperatingMode": list(OPERATING_MODES),
            "Average": ["1", "2", "4", "8", "16", "32", "64"],
            "Integration": list(INTEGRATIONS)[:3],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters. They are converted and checked in configure."""
        self.devID = str(parameters.get("Port", "")).lower()

        self.sweepmode = parameters.get("SweepMode", "None")
        self.stepmode = parameters.get("StepMode", "None")

        self.value_type_rms = parameters.get("ValueTypeRMS", "Voltage RMS in V:")
        self.value_rms_string = str(parameters.get("ValueRMS", "0.02"))

        self.value_type_bias = parameters.get("ValueTypeBias", "Voltage bias in V:")
        self.value_bias_string = str(parameters.get("ValueBias", "0.0"))

        self.bias_source = parameters.get("BiasSource", BIAS_INTERNAL)
        self.aux_output_string = str(parameters.get("BiasAuxOutput", "1"))

        self.integration_string = parameters.get("Integration", "Short -> medium precision")
        self.average_string = str(parameters.get("Average", "1"))
        self.frequency_string = str(parameters.get("Frequency", "1000.0"))

        self.operating_mode_string = parameters.get("OperatingMode", "4-Terminal")

    def connect(self) -> None:
        """Open a LabOne API session and connect the device."""
        dev_explorer = zhinst_core.ziDiscovery()
        dev_explorer.find(self.devID)
        cpars = dev_explorer.get(self.devID)
        if cpars["apilevel"] != API_LEVEL:
            debug(f"Zurich Instruments MFIA: API level {cpars['apilevel']} differs from {API_LEVEL} of the driver.")

        self.daq = zhinst_core.ziDAQServer(cpars["serveraddress"], cpars["serverport"], cpars["apilevel"])
        self.daq.connectDevice(self.devID, cpars["interfaces"][0])  # blocking

        self.polling_topic = f"/{self.devID}/imps/0/sample"

    def disconnect(self) -> None:
        """Disconnect the device from the LabOne API session."""
        if self.daq:
            self.daq.disconnectDevice(self.devID)

    def initialize(self) -> None:
        """Read which current and voltage inputs the impedance unit uses."""
        imp_index = 0
        self.curr_index = self.daq.getInt(f"/{self.devID}/imps/{imp_index}/current/inputselect")
        self.volt_index = self.daq.getInt(f"/{self.devID}/imps/{imp_index}/voltage/inputselect")

    def configure(self) -> None:
        """Convert and check the GUI parameters, then set up the impedance measurement."""
        self._convert_gui_parameters()
        self._check_bias_configuration()

        retries = 5
        for i in range(retries):
            if self._subscribe_polling_topic():
                break  # we can go ahead if the subscribing worked

            if i == retries - 1:
                msg = f"Unable to subscribe to the topic {self.polling_topic} with {retries} retries."
                raise RuntimeError(msg)

        # all settings are collected in a list and sent at once at the end of this function
        settings = [
            [f"/{self.devID}/system/impedance/precision", self.precision],
            # cable length correction switched off, feature can be added later
            [f"/{self.devID}/system/impedance/calib/cablelength", 0],
            # enable the impedance measurement, needed for an MFLI or if it was disabled beforehand
            [f"/{self.devID}/imps/0/enable/on", 1],
            [f"/{self.devID}/imps/0/mode", self.operating_mode],  # 4-Terminal (0) or 2-Terminal (1)
            [f"/{self.devID}/imps/0/auto/inputrange", 1],  # input range is adjusted dynamically
            [f"/{self.devID}/demods/0/rate", self.sampling_rate],  # sampling rate in 1/s
            [f"/{self.devID}/imps/0/auto/bw", 1],  # automatic bandwidth
            [f"/{self.devID}/imps/0/freq", self.frequency],  # oscillator frequency
            [f"/{self.devID}/imps/0/output/amplitude", self.value_rms],  # oscillator signal
        ]

        # DC bias, the nodes depend on the bias source selected by the user
        settings += self._get_bias_setup_settings()
        settings += self._get_bias_value_settings(self.value_bias)

        self._set_nodes(settings)

        self.time_constant = self._read_time_constant()

    def unconfigure(self) -> None:
        """Unsubscribe all topics, set the oscillator to a small amplitude and the bias back to 0 V."""
        self.daq.unsubscribe("*")

        settings = [
            [f"/{self.devID}/imps/0/output/amplitude", 0.02],  # oscillator signal back to a small value
        ]
        settings += self._get_bias_reset_settings()  # bias back to 0 V and bias source switched off

        self._set_nodes(settings)

    def poweron(self) -> None:
        """Switch the signal output on."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Switch the signal output off."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the sweep value and the step value, i.e. frequency and/or bias."""
        settings = []

        if self.sweepmode != "None":
            sweep_value = float(self.value)

            if self.sweepmode.startswith("Frequency"):
                settings += [[f"/{self.devID}/imps/0/freq", sweep_value]]
                self.frequency = sweep_value

                if "bias" in self.stepmode:
                    settings += self._get_bias_value_settings(float(self.stepvalue))

            else:
                settings += self._get_bias_value_settings(sweep_value)

                if self.stepmode.startswith("Frequency"):
                    step_value = float(self.stepvalue)
                    settings += [[f"/{self.devID}/imps/0/freq", step_value]]
                    self.frequency = step_value

        if len(settings) > 0:
            self._set_nodes(settings)
            self.time_constant = self._read_time_constant()

    def adapt(self) -> None:
        """Autorange the inputs, wait for a new value and then for the settling time."""
        # 1. the range must be correct; even if 'apply' is not called, external changes might need a new autorange
        trigger_auto_ranging = [
            [f"/{self.devID}/currins/{self.curr_index}/autorange", 1],
            [f"/{self.devID}/sigins/{self.volt_index}/autorange", 1],
        ]
        self.daq.set(trigger_auto_ranging)

        t_start = time.time()
        finished = False

        while not finished:
            time.sleep(0.01)  # to proceed as soon as possible when autoranging has finished
            if self.is_run_stopped():
                return
            currins_autorange = self.daq.getInt(f"/{self.devID}/currins/{self.curr_index}/autorange")
            sigins_autorange = self.daq.getInt(f"/{self.devID}/sigins/{self.volt_index}/autorange")

            # autoranging has finished when the device has set both nodes back to 0
            finished = (currins_autorange == 0) and (sigins_autorange == 0)

            if time.time() - t_start > self.timeout_autorange:
                msg = f"Unable to autorange the inputs within {self.timeout_autorange} s."
                raise TimeoutError(msg)

        # 2. poll a new value to make sure that new values have arrived
        self.daq.sync()  # needed to empty the buffer

        poll_length = 0.01  # in s, poll quickly to know when the first value is available
        poll_timeout = 5000  # in ms, wait up to 5000 ms for a new value
        poll_flags = 0
        poll_return_flat_dict = True
        self.daq.poll(poll_length, poll_timeout, poll_flags, poll_return_flat_dict)

        # 3. after a new value has arrived, wait for the settling time to have good values in 'measure'
        time.sleep(16.0 * self.time_constant)

    def measure(self) -> None:
        """Poll as many values as needed for the average and calculate R and X."""
        self.daq.sync()  # empties the buffer, as values from the settling process are not wanted

        # poll as many values as needed for the average; 0.1 is added to get at least that number of values
        poll_length = (self.average + 0.1) / self.sampling_rate
        poll_timeout = 10000  # in ms, wait up to 10000 ms for a new value
        poll_flags = 0
        poll_return_flat_dict = True
        data = self.daq.poll(poll_length, poll_timeout, poll_flags, poll_return_flat_dict)

        impedance = np.mean(data[self.polling_topic]["z"])  # average of all polled values

        self.R = impedance.real
        self.X = impedance.imag
        self.F = np.mean(data[self.polling_topic]["frequency"])
        self.Bias = self.get_bias()

    def call(self) -> list[float]:
        """Return resistance, reactance, frequency and bias."""
        return [self.R, self.X, self.F, self.Bias]

    # Communication commands, e.g. for the SweepMe! Instrument Control. They need 'connect' and work on the
    # impedance unit 0.

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the device type and the device ID, e.g. 'MFIA dev1234'."""
        device_type = self.daq.getString(f"/{self.devID}/features/devtype")
        return f"{device_type} {self.devID}"

    @command
    def set_output(self, output: bool) -> None:
        """Switch the signal output of the impedance unit on or off."""
        self._set_nodes([[f"/{self.devID}/imps/0/output/on", int(output)]])

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the oscillator frequency in Hz."""
        self._set_nodes([[f"/{self.devID}/imps/0/freq", float(frequency)]])
        self.frequency = frequency

    @command
    def set_amplitude(self, amplitude: Volts) -> None:
        """Set the amplitude of the oscillator signal of the impedance unit."""
        self._set_nodes([[f"/{self.devID}/imps/0/output/amplitude", float(amplitude)]])

    @command
    def set_bias(self, bias: Volts) -> None:
        """Set the DC bias in V at the selected bias source. Nothing is set with the bias source 'External'."""
        self._set_nodes(self._get_bias_value_settings(bias))

    @command(returns=("bias",), reads="setpoint")
    def get_bias(self) -> Volts:
        """Return the DC bias in V set at the selected bias source, NaN with the bias source 'External'."""
        if self.bias_source == BIAS_INTERNAL:
            return self.daq.getDouble(f"/{self.devID}/imps/0/bias/value")

        if self.bias_source == BIAS_AUX_OUTPUT:
            return self.daq.getDouble(f"/{self.devID}/auxouts/{self.aux_output_index}/offset")

        return float("nan")  # "External", the applied bias is unknown to this driver

    @command(returns=("time_constant",), reads="state")
    def get_time_constant(self) -> Seconds:
        """Return the time constant of demodulator 0 in s, which the automatic bandwidth sets."""
        return self._read_time_constant()

    # Helpers

    def _convert_gui_parameters(self) -> None:
        """Convert the stored GUI parameters and check them."""
        self.value_rms = float(self.value_rms_string)
        self.value_bias = float(self.value_bias_string)
        self.frequency = float(self.frequency_string)
        self.average = int(self.average_string)

        if self.integration_string not in INTEGRATIONS:
            msg = f"Integration '{self.integration_string}' is unknown. Choose one of {list(INTEGRATIONS)[:3]}."
            raise ValueError(msg)
        self.precision = INTEGRATIONS[self.integration_string]

        if self.operating_mode_string not in OPERATING_MODES:
            msg = f"Operating mode '{self.operating_mode_string}' is unknown. Choose one of {list(OPERATING_MODES)}."
            raise ValueError(msg)
        self.operating_mode = OPERATING_MODES[self.operating_mode_string]

        if self.bias_source not in BIAS_SOURCES:
            msg = f"Bias source '{self.bias_source}' is unknown. Choose one of {BIAS_SOURCES}."
            raise ValueError(msg)

        if self.aux_output_string not in AUX_OUTPUTS:
            msg = f"Bias aux output '{self.aux_output_string}' is unknown. Choose one of {AUX_OUTPUTS}."
            raise ValueError(msg)
        self.aux_output_index = int(self.aux_output_string) - 1

    def _check_bias_configuration(self) -> None:
        """Check whether the requested bias can be applied by the selected bias source.

        None of the bias sources of this instrument can source a current, and an external bias source
        cannot be swept by this driver.
        """
        bias_is_used = self.bias_source != BIAS_EXTERNAL or "bias" in self.sweepmode or "bias" in self.stepmode

        if not bias_is_used:
            return

        bias_types = [self.value_type_bias]
        if "bias" in self.sweepmode:
            bias_types.append(self.sweepmode)
        if "bias" in self.stepmode:
            bias_types.append(self.stepmode)

        if any(bias_type.startswith("Current") for bias_type in bias_types):
            msg = (
                "The Zurich Instruments MFIA driver can only apply a voltage bias. "
                "Please select 'Voltage bias in V' instead of 'Current bias in A'."
            )
            raise ValueError(msg)

        if self.bias_source == BIAS_EXTERNAL and ("bias" in self.sweepmode or "bias" in self.stepmode):
            msg = (
                "The bias source 'External' means that the bias is applied by another instrument, "
                f"so this driver cannot sweep it. Please choose the bias source '{BIAS_INTERNAL}' or "
                f"'{BIAS_AUX_OUTPUT}', or sweep the bias with the driver of the biasing instrument."
            )
            raise ValueError(msg)

    def _get_bias_setup_settings(self) -> list[list]:
        """Return the settings that switch on the selected bias source. Sent once during 'configure'."""
        if self.bias_source == BIAS_INTERNAL:
            return [
                # the bias value alone has no effect, the bias source must be enabled explicitly
                [f"/{self.devID}/imps/0/bias/enable", 1],
            ]

        if self.bias_source == BIAS_AUX_OUTPUT:
            return [
                # the Auxiliary Output must output a static level, otherwise a signal is added to the bias
                [f"/{self.devID}/auxouts/{self.aux_output_index}/outputselect", -1],  # -1 = Manual
                [f"/{self.devID}/auxouts/{self.aux_output_index}/preoffset", 0.0],
                [f"/{self.devID}/auxouts/{self.aux_output_index}/scale", 1.0],
                # adds the signal that is present at Aux Input 1 to the Signal Output
                [f"/{self.devID}/sigouts/0/add", 1],
            ]

        return []  # "External", the bias is applied by another instrument

    def _get_bias_value_settings(self, bias: float) -> list[list]:
        """Return the settings that apply the bias in V using the selected bias source."""
        if self.bias_source == BIAS_INTERNAL:
            return [[f"/{self.devID}/imps/0/bias/value", float(bias)]]

        if self.bias_source == BIAS_AUX_OUTPUT:
            return [[f"/{self.devID}/auxouts/{self.aux_output_index}/offset", float(bias)]]

        return []  # "External", the bias is applied by another instrument

    def _get_bias_reset_settings(self) -> list[list]:
        """Return the settings that set the bias back to 0 V and switch the bias source off."""
        if self.bias_source == BIAS_INTERNAL:
            return [
                [f"/{self.devID}/imps/0/bias/value", 0.0],
                [f"/{self.devID}/imps/0/bias/enable", 0],
            ]

        if self.bias_source == BIAS_AUX_OUTPUT:
            return [
                [f"/{self.devID}/auxouts/{self.aux_output_index}/offset", 0.0],
                [f"/{self.devID}/sigouts/0/add", 0],
            ]

        return []  # "External", the bias is applied by another instrument

    def _set_nodes(self, settings: list[list]) -> None:
        """Send a list of [node, value] settings and wait until the device has applied them."""
        if len(settings) > 0:
            self.daq.set(settings)
            self.daq.sync()

    def _read_time_constant(self) -> float:
        """Return the time constant of demodulator 0 in s."""
        return self.daq.getDouble(f"/{self.devID}/demods/0/timeconstant")

    def _subscribe_polling_topic(self) -> bool:
        """Subscribe to the polling topic and return whether it worked."""
        try:
            self.daq.subscribe(self.polling_topic)
        except Exception:  # the SDK raises several error types, configure retries
            error(f"Unable to subscribe to the topic {self.polling_topic} of the Zurich Instruments MFIA.")
            return False
        return True
