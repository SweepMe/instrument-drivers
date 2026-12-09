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
#
# The amfTools library included with this driver is not covered by the MIT License and remains subject to its own
# separate license terms. Users must comply with the amfTools license conditions; SweepMe! has obtained explicit
# permission from AMF to redistribute the library together with this driver.
#
# SweepMe! driver
# * Module: Switch
# * Instrument: AMF LSPone-Series

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

import amfTools
from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# GUI label -> speed mode of amfTools.setFlowRate
SPEED_MODES: dict[str, int] = {
    "Standard": 2,
    "Low": 1,
    "Ultra Low": 0,
}

# GUI label -> argument of amfTools.setPlungerForce
PLUNGER_FORCE_MODES: dict[str, int] = {
    "High force": 0,
    "Normal force": 1,
    "Medium force": 2,
    "Low force": 3,
}

# GUI label -> argument of amfTools.setMicrostepResolution
MICROSTEP_RESOLUTIONS: dict[str, int] = {
    "0.01 mm": 0,
    "0.00125 mm": 1,
}

VALVE_MOVE_MODES = ("Shortest Way", "Clockwise", "Counter-Clockwise")

PUMP_TIMEOUT = 300.0
"""Time in s to wait for a pump operation to finish."""

Microliters = Annotated[int, Unit("µl")]
MicrolitersPerMinute = Annotated[float, Unit("µl/min")]
Milliamperes = Annotated[float, Unit("mA")]
Seconds = Annotated[float, Unit("s")]
SpeedMode = Literal[0, 1, 2]
PlungerForce = Literal[0, 1, 2, 3]
MicrostepResolution = Literal[0, 1]


class Device(EmptyDevice):
    """Driver for the AMF LSPone-Series."""

    def __init__(self) -> None:
        """Initialize the driver class and the instrument parameters."""
        super().__init__()

        self.shortname = "LSPone-Series"  # short name will be shown in the sequencer

        # SweepMe! parameters
        self.variables = ["Valve position", "Flow rate", "Plunger current"]
        self.units = ["", "µl/min", "mA"]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        # Communication Parameters
        self.port_string: str = ""
        self.port_manager = False
        self.communication_identifier: str = ""  # key to identify shared amf instance via self.device_communication
        self.amf: amfTools.AMF | None = None

        # GUI parameters as set by the user, converted in _convert_gui_parameters()
        self.gui_parameters: dict[str, Any] = {}
        self.speed: str = "Standard"
        self.plunger_force_mode: str = "Normal force"
        self.microstep_resolution: str = "0.01 mm"
        self.valve_move_mode: str = "Shortest Way"
        self.wait_for_pump_finish: bool = False
        self.empty_on_start: bool = False

        # Converted parameters
        self.volume: int = 10
        self.flow_rate_ul_min: float = 0.0  # always convert to µl/min
        self.valve: int = 1
        self.syringe_volume: int = 5000  # in µl
        self.empty_valve: int = 1
        self.empty_flow_rate_ul_min: float = 1000.0  # in µl/min

        # Measured values
        self.valve_position: int = 0
        self.measured_flow_rate: float = float("nan")
        self.plunger_current: float = float("nan")

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters = {
            "Volume in µl": 500,
            "Flow rate in µl/min": 100.0,
            " ": None,
            "Valve": 1,
            "Valve mode": list(VALVE_MOVE_MODES),
            "Speed": list(SPEED_MODES),
            "Syringe volume in µl": 5000,
            "Plunger force": list(PLUNGER_FORCE_MODES),
            "Microstep resolution": list(MICROSTEP_RESOLUTIONS),
            "  ": None,
            "Wait for pump finish": False,
            "Empty on start": False,
        }
        if parameters.get("Empty on start", False):
            new_parameters["Empty in valve"] = 1
            new_parameters["Empty rate in µl/min"] = 1000.0

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Receive the values of the GUI parameters that were set by the user in the SweepMe! GUI."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")

        self.valve_move_mode = parameters.get("Valve mode", "Shortest Way")
        self.speed = parameters.get("Speed", "Standard")
        self.plunger_force_mode = parameters.get("Plunger force", "Normal force")
        self.microstep_resolution = parameters.get("Microstep resolution", "0.01 mm")
        self.wait_for_pump_finish = parameters.get("Wait for pump finish", False)
        self.empty_on_start = parameters.get("Empty on start", False)

    def find_ports(self) -> list[str]:
        """Return a list of available ports for the device."""
        list_amf = amfTools.util.getProductList(silent_mode=True)
        if not list_amf:
            return ["No AMF product found"]

        return [amf_info.comPort for amf_info in list_amf]

    def connect(self) -> None:
        """The amfTools library allows only single connections, so we share the communication object."""
        self.communication_identifier = f"AMF_{self.port_string}"
        if self.communication_identifier not in self.device_communication:
            self.amf = self._create_amf_instance(self.port_string)
            self.device_communication[self.communication_identifier] = self.amf
        else:
            self.amf = self.device_communication[self.communication_identifier]

    def disconnect(self) -> None:
        """Disconnect from the device. This function is called only once at the end of the measurement."""
        if self.communication_identifier in self.device_communication:
            self.amf.disconnect()
            del self.device_communication[self.communication_identifier]

    def initialize(self) -> None:
        """Home the pump if needed and empty the syringe if selected."""
        # Converted here already, as emptying the syringe needs the flow rate settings before configure() runs
        self._convert_gui_parameters()

        if not self.is_homed():
            self.home()

        # Move to the selected valve and dispense.
        if self.empty_on_start:
            self.set_valve(self.empty_valve)
            self.set_flow_rate(self.empty_flow_rate_ul_min)
            self.set_plunger_position(0)
            self.wait_for_pump(PUMP_TIMEOUT)

    def configure(self) -> None:
        """Configure the device. This function is called every time the device is used in the sequencer."""
        self._convert_gui_parameters()

        self.set_valve(self.valve)
        self.set_microstep_resolution(MICROSTEP_RESOLUTIONS[self.microstep_resolution])
        self.set_syringe_volume(self.syringe_volume)
        self.set_plunger_force(PLUNGER_FORCE_MODES[self.plunger_force_mode])
        self.set_flow_rate(self.flow_rate_ul_min)

    def unconfigure(self) -> None:
        """Unconfigure the device. This function is called when the procedure leaves a branch of the sequencer."""
        self.stop()

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Apply a changed flow rate, volume or valve during the run."""
        self.apply_gui_parameters(parameters)
        if "Flow rate in µl/min" in keys:
            self.flow_rate_ul_min = self._to_float(parameters.get("Flow rate in µl/min", 0.0), "Flow rate")
            self.set_flow_rate(self.flow_rate_ul_min)
        if "Volume in µl" in keys:
            self.volume = self._to_int(parameters.get("Volume in µl", 10), "Volume")
        if "Valve" in keys:
            self.valve = self._to_int(parameters.get("Valve", 1), "Valve")
            self.set_valve(self.valve)

    def signin(self) -> None:
        """This function is called whenever a module higher up in the sequencer changes its sweep value."""
        self.pump_volume(volume=self.volume)

    def trigger_ready(self) -> None:
        """Optional: wait until the pump operation is finished before starting further measurements."""
        if self.wait_for_pump_finish:
            self.wait_for_pump(PUMP_TIMEOUT)

    def measure(self) -> None:
        """Read the valve position, the flow rate and the plunger current."""
        self.valve_position = self.get_valve_position()
        self.measured_flow_rate = self.get_flow_rate()
        self.plunger_current = self.get_plunger_current()

    def call(self) -> list[float]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        return [self.valve_position, self.measured_flow_rate, self.plunger_current]

    # --- Helpers ------------------------------------------------------------------------------------------------

    def _convert_gui_parameters(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters
        self.volume = self._to_int(parameters.get("Volume in µl", 10), "Volume")
        self.flow_rate_ul_min = self._to_float(parameters.get("Flow rate in µl/min", 0.0), "Flow rate")
        self.valve = self._to_int(parameters.get("Valve", 1), "Valve")
        self.syringe_volume = self._to_int(parameters.get("Syringe volume in µl", 5000), "Syringe volume")
        if self.empty_on_start:
            self.empty_valve = self._to_int(parameters.get("Empty in valve", 1), "Empty in valve")
            self.empty_flow_rate_ul_min = self._to_float(parameters.get("Empty rate in µl/min", 1000.0), "Empty rate")

        for name, value, allowed in (
            ("Valve mode", self.valve_move_mode, VALVE_MOVE_MODES),
            ("Speed", self.speed, SPEED_MODES),
            ("Plunger force", self.plunger_force_mode, PLUNGER_FORCE_MODES),
            ("Microstep resolution", self.microstep_resolution, MICROSTEP_RESOLUTIONS),
        ):
            if value not in allowed:
                msg = f"Unknown {name.lower()} '{value}'. Use one of {list(allowed)}."
                raise ValueError(msg)

    @staticmethod
    def _to_float(value: Any, name: str) -> float:  # noqa: ANN401 - a GUI value
        """Convert a GUI value to float."""
        try:
            return float(value)
        except (TypeError, ValueError):
            msg = f"Invalid {name.lower()} '{value}'. Enter a number."
            raise ValueError(msg) from None

    @staticmethod
    def _to_int(value: Any, name: str) -> int:  # noqa: ANN401 - a GUI value
        """Convert a GUI value to int, also from a text such as '500.0'."""
        return int(Device._to_float(value, name))

    @staticmethod
    def _create_amf_instance(identifier: str) -> amfTools.AMF:
        """Connect to the AMF device and return the AMF instance."""
        list_amf = amfTools.util.getProductList(silent_mode=True)
        for amf_info in list_amf:
            if amf_info.comPort == identifier:
                return amfTools.AMF(amf_info)

        msg = f"AMF product on port {identifier} not found. Please check your connections."
        raise ConnectionAbortedError(msg)

    # --- Communication commands ---------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return product family, serial number and firmware version of the pump."""
        family = self.amf.getProductFamily()
        serial_number = self.amf.getSerialNumber()
        firmware = self.amf.getFirmwareVersion()
        return f"{family}, {serial_number}, {firmware}"

    @command(returns=("homed",), reads="state")
    def is_homed(self) -> bool:
        """Return whether the pump is homed."""
        return bool(self.amf.getHomeStatus())

    @command
    def home(self) -> None:
        """Home the valve and the plunger and wait until it is done."""
        self.amf.home()

    @command(kind="run")
    def pump_volume(self, volume: Microliters) -> None:
        """Start pumping a volume without waiting: positive to pick up, negative to dispense, 0 stops the pump."""
        if volume > 0:
            self.amf.pumpPickupVolume(
                volume=volume,
                block=False,
            )
        elif volume < 0:
            self.amf.pumpDispenseVolume(
                volume=abs(volume),
                block=False,
            )
        else:
            self.amf.hardStop()

    @command(kind="run")
    def set_plunger_position(self, plunger_position: int) -> None:
        """Start moving the plunger to an absolute position in steps without waiting; 0 empties the syringe."""
        self.amf.pump(plunger_position, block=False)

    @command
    def stop(self) -> None:
        """Stop the pump immediately."""
        self.amf.hardStop()

    @command(returns=("pump_busy",), reads="state")
    def is_pump_busy(self) -> bool:
        """Return whether the pump is still executing an operation."""
        return self.amf.getPumpStatus() != 0

    @command(kind="run", composite=True)
    def wait_for_pump(self, timeout: Seconds) -> None:
        """Wait until the pump operation is finished, the run is stopped or the timeout is over."""
        time_start = time.time()
        while not self.is_run_stopped() and time.time() - time_start <= timeout:
            if not self.is_pump_busy():
                break
            time.sleep(0.1)

    @command
    def set_flow_rate(self, flow_rate: MicrolitersPerMinute) -> None:
        """Set the flow rate, with the speed mode and syringe volume of the GUI."""
        self.amf.setFlowRate(
            flowRate=flow_rate,
            speedMode=SPEED_MODES[self.speed],
            syringeVolume=self.syringe_volume,
            silentMode=True,
        )

    @command(returns=("flow_rate",), reads="setpoint")
    def get_flow_rate(self) -> MicrolitersPerMinute:
        """Return the flow rate setpoint."""
        return self.amf.getFlowRate()

    @command
    def set_valve(self, valve: int) -> None:
        """Move the valve to a port, the way the GUI's valve mode selects."""
        if self.valve_move_mode == "Clockwise":
            self.amf.valveClockwiseMove(target=valve)

        elif self.valve_move_mode == "Counter-Clockwise":
            self.amf.valveCounterClockwiseMove(target=valve)

        else:  # Shortest Way
            self.amf.valveShortestPath(target=valve)

    @command(returns=("valve",), reads="setpoint")
    def get_valve_position(self) -> int:
        """Return the port the valve is at."""
        return self.amf.getValvePosition()

    @command(returns=("plunger_current",))
    def get_plunger_current(self) -> Milliamperes:
        """Measure the plunger current."""
        return self.amf.getPlungerCurrent() * 10  # the pump answers in units of 10 mA

    @command
    def set_microstep_resolution(self, microstep_resolution: MicrostepResolution) -> None:
        """Set the microstep resolution: 0 for 0.01 mm, 1 for 0.00125 mm steps."""
        self.amf.setMicrostepResolution(microstep_resolution)

    @command
    def set_syringe_volume(self, syringe_volume: Microliters) -> None:
        """Set the syringe volume used to calculate volumes and flow rates."""
        self.amf.setSyringeSize(syringe_volume)

    @command
    def set_plunger_force(self, plunger_force: PlungerForce) -> None:
        """Set the plunger force: 0 high, 1 normal, 2 medium, 3 low."""
        self.amf.setPlungerForce(plunger_force)
