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
# SweepMe! driver
# * Module: SMU
# * Instrument: Keithley 6430

"""SweepMe! driver for the Keithley 6430 Sub-Femtoamp Remote SourceMeter."""

from __future__ import annotations

import contextlib
import math
import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Range, Selector, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

# Power line frequency in Hz, used to convert NPLC into seconds
LINE_FREQUENCY = 50.0

# Upper bound on how many source-delay-plus-measure cycles one reading can cost. Autoranging
# repeats the whole cycle, source delay included, once per range it steps through, so the worst
# case scales with the number of current ranges rather than with the measurement time alone.
# Measured on a 6430 sweeping into the pA ranges: at a 1 s source delay a single reading took up
# to 19 s, and at 5 s it exceeded 60 s. Raise this if a slow but healthy sweep still times out.
MAX_CYCLES_PER_READING = 20

# The instrument reports an overflow as +/-9.91e37; anything beyond this limit is returned as NaN
OVERFLOW_LIMIT = 9.9e37

# What the communication commands take and answer. The text choices use the SCPI spelling the driver sends.
Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Seconds = Annotated[float, Unit("s")]
Ohms = Annotated[float, Unit("Ohm")]
# Amplitudes of the fixed source: -210 V to 210 V, -105 mA to 105 mA (manual 17-68)
SourceVoltage = Annotated[Volts, Range(-210.0, 210.0)]
SourceCurrent = Annotated[Amperes, Range(-105e-3, 105e-3)]
# Source and trigger delay: 0 to 999.9999 s (manual 17-71 and 17-105)
MAX_DELAY = 999.9999
Delay = Annotated[Seconds, Range(0.0, MAX_DELAY)]
# Integration time: 0.01 to 10 power line cycles
Nplc = Annotated[float, Range(0.01, 10.0)]
# Repeat filter count: 1 to 100 (manual 17-62)
MAX_AVERAGE = 100
FilterCount = Annotated[int, Range(1, MAX_AVERAGE)]
# Buffer size and trigger count: 1 to 2500 (manual 17-101 and 17-104)
BufferSize = Annotated[int, Range(1, 2500)]
TriggerCount = Annotated[int, Range(1, 2500)]
SourceFunction = Literal["VOLTage", "CURRent"]
Source = Annotated[SourceFunction, Selector()]
SourceMode = Literal["FIXed", "SWEep", "LIST"]
SenseFunction = Literal["VOLT", "CURR", "RES"]
SpeedFunction = Literal["VOLT", "CURR"]
SweepSpacing = Literal["LINear", "LOGarithmic"]
SweepRanging = Literal["BEST", "AUTO", "FIXed"]
BufferControl = Literal["NEXT", "NEVer"]
BufferFeed = Literal["SENSe1", "CALCulate1", "CALCulate2"]

# SweepMode option -> source function, None for a module that only measures
SWEEP_MODES: dict[str, SourceFunction | None] = {
    "None": None,
    "Voltage in V": "VOLTage",
    "Current in A": "CURRent",
}

# Speed option -> integration time in power line cycles. Versions from December 2025 stored the speed as a number of
# power line cycles; configure() still accepts such a number.
SPEEDS: dict[str, float] = {
    "Fast": 0.01,
    "Medium": 0.1,
    "Slow": 1.0,
    "Very Slow": 10.0,
}

# Range option -> current measurement range in A. The ranges from 1 pA to 100 nA need the Remote PreAmp.
CURRENT_RANGES: dict[str, float] = {
    "100 mA": 1e-1,
    "10 mA": 1e-2,
    "1 mA": 1e-3,
    "100 µA": 1e-4,
    "10 µA": 1e-5,
    "1 µA": 1e-6,
    "100 nA": 1e-7,
    "10 nA": 1e-8,
    "1 nA": 1e-9,
    "100 pA": 1e-10,
    "10 pA": 1e-11,
    "1 pA": 1e-12,
}
AUTO = "Auto"
LOWEST_CURRENT_RANGE = min(CURRENT_RANGES.values())
# Range option "Auto - Limited <range>" -> lowest range autoranging may switch to
AUTORANGE_LIMITS: dict[str, float] = {f"Auto - Limited {label}": value for label, value in CURRENT_RANGES.items()}
CURRENT_RANGE_OPTIONS: list[str] = [AUTO, *AUTORANGE_LIMITS, *CURRENT_RANGES]

# RangeVoltage option -> voltage measurement range in V
VOLTAGE_RANGES: dict[str, float] = {
    "200 V": 200.0,
    "20 V": 20.0,
    "2 V": 2.0,
    "200 mV": 0.2,
}
VOLTAGE_RANGE_OPTIONS: list[str] = [AUTO, *VOLTAGE_RANGES]

# Option of the SMU module's SweepValue field when the driver offers 'ListSweepCheck'
LIST_SWEEP = "List sweep"
LIST_TYPES = ["Sweep", "Custom"]
# ListSweepStepPointsType option -> spacing of the sweep points, None for a step width
STEP_POINTS_TYPES: dict[str, SweepSpacing | None] = {
    "Step width:": None,
    "Points (lin.):": "LINear",
    "Points (log.):": "LOGarithmic",
}
# The instrument takes at most 100 values in a source list
MAX_LIST_POINTS = 100

# Each reading consists of voltage, current, resistance, time stamp and status
VALUES_PER_READING = 5

# Bits of the status word of a reading that are worth a message in the Debug widget
STATUS_BITS: dict[int, str] = {
    0: "Over range",
    3: "In compliance",
    4: "Over voltage protection reached",
    16: "In range compliance",
}


class Device(EmptyDevice):
    """Driver for the Keithley 6430 Sub-Femtoamp Remote SourceMeter.

    The user documentation is in doc/description.md.
    """

    def __init__(self) -> None:
        """Define the returned variables, the port and the default settings."""
        super().__init__()

        self.shortname = "6430"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        self.port_manager = True
        self.port_properties = {
            # Communication timeout only. Waiting for a measurement to finish is handled by the
            # polling loop in read_result, so that a run stays abortable.
            "timeout": 1,  # seconds
            # The 6430 terminates what it sends to the controller with <CR>, <CR+LF>, <LF> or
            # <LF+CR>, selected at MENU -> COMMUNICATION -> RS-232 -> TERMINATOR and not readable
            # over SCPI (manual 13-17). Reading with the wrong terminator does not fail, it burns a
            # full timeout on every read. Carriage return covers <CR>, <CR+LF> and <LF+CR>. Only
            # the read direction is affected; the instrument accepts our commands either way.
            "EOLread": "\r",
        }
        self.port_types = ["GPIB", "COM", "TCPIP"]
        self.port_string: str = ""  # port as selected in the GUI, shared key for all instances on that port

        # GUI parameters as handed over, converted in configure()
        self.gui_parameters: dict[str, Any] = {}

        # Measurement parameters
        self.source_function: SourceFunction | None = None
        self.compliance: float = 0.0
        self.speed: float = 1.0  # NPLC
        self.averages: int = 1
        self.source_delay: float | None = None  # None while the instrument chooses the delay itself
        # Source delay in seconds once resolved, 0.0 while the instrument chooses it itself.
        # Only used to size the read timeout.
        self.source_delay_seconds: float = 0.0
        self.current_measurement_range: str = AUTO
        self.voltage_measurement_range: str = AUTO
        self.measured_current: float | list[float] = 0.0
        self.measured_voltage: float | list[float] = 0.0
        self.time_stamps: list[float] = []

        # List Mode
        self.list_mode: bool = False
        self.list_type: str = "Sweep"
        self.list_start: float = 0.0
        self.list_end: float = 1.0
        self.list_step_points_type: str = "Step width:"
        self.list_step_points_value: float = 0.0
        self.list_custom_values: list[float] = []
        self.list_hold_time: float = 0.1
        self.list_delay_time: float = 0.1
        self.list_expected_time: float = 0.0  # estimated sweep duration in seconds, set in configure_list_mode

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Determine the new GUI parameters of the driver depending on the current parameters."""
        new_parameters: dict[str, Any] = {
            "SweepMode": list(SWEEP_MODES),
            "Compliance": "0.0",
            "Speed": list(SPEEDS),
            "Average": 1,
            "Source delay in s": AUTO,
            # List Mode Parameters
            "ListSweepCheck": False,
            "ListSweepType": LIST_TYPES,
            "ListSweepStart": 0.5,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": list(STEP_POINTS_TYPES),
            "ListSweepStepPointsValue": 0.1,
            "ListSweepCustomValues": "",
            "ListSweepHoldtime": 0.1,
            "ListSweepDelaytime": 0.1,
        }

        # Measurement ranges can only be set for the non-source parameter
        selected_sweepmode = parameters.get("SweepMode", "None")
        if SWEEP_MODES.get(selected_sweepmode) == "VOLTage":
            new_parameters["Range"] = CURRENT_RANGE_OPTIONS
        elif SWEEP_MODES.get(selected_sweepmode) == "CURRent":
            new_parameters["RangeVoltage"] = VOLTAGE_RANGE_OPTIONS

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; they are converted and checked in configure().

        Converting here is avoided on purpose: while SweepMe! builds the GUI, fields can arrive empty, and an exception
        in this method makes SweepMe! drop the remaining values of the module when a sequence is loaded.
        """
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", "")
        self.list_mode = parameters.get("SweepValue", "") == LIST_SWEEP

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        if self.list_mode:
            self.variables.append("Timestamp")
            self.units.append("s")
            self.plottype.append(True)
            self.savetype.append(True)

    def initialize(self) -> None:
        """Reset the instrument once at the start of the run."""
        # A run that failed mid-exchange can leave an unread answer in the input buffer, which would then be handed to
        # the first read of this run, so start from an empty buffer. Only the first instance on a port may do this: on
        # a COM port clear() also drops bytes still waiting to be sent, which cuts off the commands another instance
        # on the same port has just written and leaves the instrument stuck on half a command.
        clear_key = f"SMU-Keithley_6430 {self.port_string} cleared"
        if clear_key not in self.device_communication:
            self.port.clear()
            self.device_communication[clear_key] = True

        self.reset()
        self.clear_error_queue()
        self.set_output(output=False)  # explicit safety
        self.set_beeper(beeper=False)

    def configure(self) -> None:
        """Convert the GUI parameters and write the configuration to the instrument."""
        self.convert_parameters()

        # The source function goes first, because the measurement ranges that can be set depend on it (manual 17-58).
        if self.source_function == "VOLTage":
            self.set_source_function("VOLTage")
            self.set_compliance_current(self.compliance)
            self.set_current_measurement_range(self.current_measurement_range)
            if not self.list_mode:
                self.set_source_mode("VOLTage", "FIXed")

        elif self.source_function == "CURRent":
            self.set_source_function("CURRent")
            self.set_compliance_voltage(self.compliance)
            self.set_voltage_measurement_range(self.voltage_measurement_range)
            if not self.list_mode:
                self.set_source_mode("CURRent", "FIXed")

        # "Auto" lets the instrument derive the delay from the active current range. A fixed value overrides it, which
        # is what keeps a reading from being taken before the new source level has been applied on the low ranges.
        if self.source_delay is None:
            self.set_source_auto_delay(source_auto_delay=True)
        else:
            self.set_source_auto_delay(source_auto_delay=False)
            self.set_source_delay(self.source_delay)

        self.set_measurement_speed("CURR", self.speed)
        self.set_measurement_speed("VOLT", self.speed)

        self.switch_off_measurement_functions()
        self.set_measurement_functions(["VOLT", "CURR"])

        if not self.list_mode:
            self.configure_measurement_buffer()

        self.configure_filters(self.averages)

        # The instrument needs about a second to work through *RST and the configuration above.
        self.wait_for_complete()

        if self.list_mode:
            self.configure_list_mode()

    def poweron(self) -> None:
        """Switch the output on when entering a sequencer branch."""
        self.set_output(output=True)

    def poweroff(self) -> None:
        """Switch the output off when leaving a sequencer branch."""
        self.output_off()

    def apply(self) -> None:
        """Set the new source level, which SweepMe! has put into self.value."""
        if self.list_mode:
            return

        if self.source_function == "VOLTage":
            self.set_voltage(float(self.value))
        elif self.source_function == "CURRent":
            self.set_current(float(self.value))

    def reach(self) -> None:
        """Wait until the instrument has applied the new source level."""
        self.wait_for_complete()

    def measure(self) -> None:
        """Trigger the acquisition of new data."""
        if self.list_mode:
            # INIT starts the full list/sweep; completion is polled in request_result before FETCh? is sent.
            self.initiate()
        else:
            # READ? is ABORt; INIT; FETCh?, and its fetch does not in fact wait for the source-measure
            # cycle to finish. On the low current ranges that produced replies assembled from two
            # acquisitions, one element carried over from the previous reading and one new, so a point
            # was measured twice at the same source level and every later row carried the previous
            # setvalue. Storing into the buffer instead lets read_result wait for a reading that has
            # actually been stored rather than trust the timing of the fetch.
            self.abort_measurement()  # back to idle, so that arming the buffer below takes effect
            self.clear_buffer()
            self.set_buffer_control("NEXT")  # store the next reading, then stop
            self.initiate()

    def request_result(self) -> None:
        """Ask the instrument for the readings of a list sweep."""
        if self.list_mode:
            # Poll until the sweep finishes, then request the buffered results. FETCh? is written here and its answer
            # read in read_result, as the hardware-tested version does, so no command wraps it.
            self.wait_for_list_complete()
            self.port.write("FETCh?")

    def read_result(self) -> None:
        """Read the measured data."""
        # The answer is a comma-separated list of values per reading: voltage, current, resistance, time stamp, status
        if self.list_mode:
            results = self.port.read()
            values = [float(res) for res in results.split(",")]
            self.measured_voltage = values[0::VALUES_PER_READING]
            self.measured_current = values[1::VALUES_PER_READING]
            self.time_stamps = values[3::VALUES_PER_READING]

        else:
            # self.speed is NPLC, a number of power line cycles, and has to be converted to seconds.
            # A fixed source delay is paid again on every cycle of an autorange search, so the
            # timeout has to scale with it instead of with the measurement time alone. The loop
            # below returns as soon as the response is complete and checks is_run_stopped() every
            # 100 ms, so a generous limit neither slows a measurement down nor makes a run harder
            # to abort; it only keeps a slow sweep from being killed.
            cycle_time = self.speed / LINE_FREQUENCY * self.averages + self.source_delay_seconds
            deadline = time.monotonic() + max(cycle_time * MAX_CYCLES_PER_READING, 60)

            # measure() cleared the buffer before triggering, so a stored reading can only be one
            # taken after the new source level was applied.
            while True:
                stored = self.query_and_wait(":TRACe:POINts:ACTual?", deadline)
                if stored is None:
                    return  # run was stopped
                if int(float(stored)) >= 1:
                    break
                time.sleep(0.1)

            reply = self.query_and_wait(":TRACe:DATA?", deadline, min_fields=VALUES_PER_READING)
            if reply is None:
                return  # run was stopped

            fields = reply.split(",")  # VOLT, CURR, RES, TIME, STATUS

            self.measured_voltage = float(fields[0])
            self.measured_current = float(fields[1])

            if abs(self.measured_voltage) >= OVERFLOW_LIMIT:
                self.measured_voltage = float("nan")
            if abs(self.measured_current) >= OVERFLOW_LIMIT:
                self.measured_current = float("nan")

            status = int(float(fields[4]))
            for bit, description in STATUS_BITS.items():
                if status >> bit & 1:
                    debug(f"Measurement status: {description}")

    def call(self) -> list[float | list[float]]:
        """Return the measurement results. Must return as many values as defined in self.variables."""
        if self.list_mode:
            return [self.measured_voltage, self.measured_current, self.time_stamps]
        return [self.measured_voltage, self.measured_current]

    # --- Communication commands: each wraps one instrument command ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the identification string of the instrument (*IDN?)."""
        return str(self.port.query("*IDN?"))

    @command
    def reset(self) -> None:
        """Reset the instrument to its *RST defaults."""
        self.port.write("*RST")

    @command
    def clear_error_queue(self) -> None:
        """Clear the error queue (:SYSTem:CLEar)."""
        self.port.write(":SYSTem:CLEar")

    @command
    def set_beeper(self, beeper: bool) -> None:
        """Switch the beeper on or off."""
        self.port.write(f"SYSTem:BEEPer:STATe {'ON' if beeper else 'OFF'}")

    @command
    def set_output(self, output: bool) -> None:
        """Switch the output on or off (:OUTPut:STATe)."""
        self.port.write(f":OUTPut:STATe {'ON' if output else 'OFF'}")

    @command(composite=True)
    def output_on(self) -> None:
        """Switch the output on."""
        self.set_output(output=True)

    @command
    def output_off(self) -> None:
        """Switch the output off by clearing the source (:SOURce1:CLEar:IMMediate)."""
        self.port.write(":SOURce1:CLEar:IMMediate")

    @command
    def set_source_function(self, source_function: SourceFunction) -> None:
        """Select the source function. *RST selects VOLTage."""
        self.port.write(f":SOURce:FUNCtion:MODE {source_function}")

    @command
    def set_source_mode(self, source: Source, source_mode: SourceMode) -> None:
        """Select a fixed level, a sweep or a list for the given source."""
        self.port.write(f"SOURce:{source}:MODE {source_mode}")

    @command
    def set_compliance_current(self, current_compliance: Amperes) -> None:
        """Set the current compliance used while sourcing voltage."""
        self.port.write(f":SENSe:CURRent:PROTection {current_compliance}")

    @command
    def set_compliance_voltage(self, voltage_compliance: Volts) -> None:
        """Set the voltage compliance used while sourcing current."""
        self.port.write(f":SENSe:VOLTage:PROTection {voltage_compliance}")

    @command
    def set_current_measure_autorange(self, current_measure_autorange: bool) -> None:
        """Switch autoranging of the current measurement on or off."""
        self.port.write(f":SENSe:CURRent:RANGe:AUTO {'ON' if current_measure_autorange else 'OFF'}")

    @command
    def set_current_autorange_lower_limit(self, current_autorange_lower_limit: Amperes) -> None:
        """Set the lowest current range that autoranging may switch to."""
        self.port.write(f":SENSe:CURRent:RANGe:AUTO:LLIMit {current_autorange_lower_limit}")

    @command
    def set_current_measure_range(self, current_measure_range: Amperes) -> None:
        """Set a fixed current measurement range, which switches autoranging off."""
        self.port.write(f":SENSe:CURRent:RANGe {current_measure_range}")

    @command
    def set_voltage_measure_autorange(self, voltage_measure_autorange: bool) -> None:
        """Switch autoranging of the voltage measurement on or off."""
        self.port.write(f":SENSe:VOLTage:RANGe:AUTO {'ON' if voltage_measure_autorange else 'OFF'}")

    @command
    def set_voltage_measure_range(self, voltage_measure_range: Volts) -> None:
        """Set a fixed voltage measurement range, which switches autoranging off."""
        self.port.write(f":SENSe:VOLTage:RANGe {voltage_measure_range}")

    @command
    def set_source_auto_delay(self, source_auto_delay: bool) -> None:
        """Let the instrument choose the source delay from the active range, or use the delay set last."""
        self.port.write(f":SOURce:DELay:AUTO {'ON' if source_auto_delay else 'OFF'}")

    @command
    def set_source_delay(self, source_delay: Delay) -> None:
        """Set the delay between applying a new source level and starting the measurement."""
        self.port.write(f":SOURce:DELay {source_delay}")

    @command
    def set_measurement_speed(self, speed_function: SpeedFunction, nplc: Nplc) -> None:
        """Set the integration time in power line cycles; the instrument uses one value for all functions."""
        self.port.write(f":SENSe:{speed_function}:NPLCycles {nplc}")

    @command
    def switch_off_measurement_functions(self) -> None:
        """Switch all measurement functions off."""
        self.port.write("SENSe:FUNCtion:OFF:ALL")

    @command
    def set_measurement_functions(self, measurement_functions: list[SenseFunction]) -> None:
        """Switch the given measurement functions on."""
        # the functions are sent comma separated in quotes: "VOLT","CURR"
        function_list = ",".join([f'"{function}"' for function in measurement_functions])
        self.port.write(f":SENSe:FUNCtion:ON {function_list}")

    @command
    def set_auto_filter(self, auto_filter: bool) -> None:
        """Switch the auto filter on or off; switching it off keeps the counts it chose for the present range."""
        self.port.write(f":SENSe:AVERage:AUTO {'ON' if auto_filter else 'OFF'}")

    @command
    def set_median_filter(self, median_filter: bool) -> None:
        """Switch the median filter on or off."""
        self.port.write(f":SENSe:MEDian:STATe {'ON' if median_filter else 'OFF'}")

    @command
    def set_moving_filter(self, moving_filter: bool) -> None:
        """Switch the moving filter on or off."""
        self.port.write(f":SENSe:AVERage:STATe {'ON' if moving_filter else 'OFF'}")

    @command
    def set_repeat_filter_count(self, repeat_filter_count: FilterCount) -> None:
        """Set how many conversions the repeat filter averages into one reading."""
        self.port.write(f":SENSe:AVERage:REPeat:COUNt {repeat_filter_count}")

    @command
    def set_repeat_filter(self, repeat_filter: bool) -> None:
        """Switch the repeat filter on or off."""
        self.port.write(f":SENSe:AVERage:REPeat:STATe {'ON' if repeat_filter else 'OFF'}")

    @command
    def set_buffer_control(self, buffer_control: BufferControl) -> None:
        """Fill the buffer with the next readings and stop (NEXT), or disable storage (NEVer)."""
        self.port.write(f":TRACe:FEED:CONTrol {buffer_control}")

    @command
    def set_buffer_feed(self, buffer_feed: BufferFeed) -> None:
        """Select which readings are stored in the buffer: raw readings (SENSe1) or math results."""
        self.port.write(f":TRACe:FEED {buffer_feed}")

    @command
    def set_buffer_size(self, buffer_size: BufferSize) -> None:
        """Set the number of readings the buffer stores."""
        self.port.write(f":TRACe:POINts {buffer_size}")

    @command
    def clear_buffer(self) -> None:
        """Clear the readings stored in the buffer."""
        self.port.write(":TRACe:CLEar")

    @command
    def abort_measurement(self) -> None:
        """Abort a running source-measure cycle and return to idle."""
        self.port.write(":ABORt")

    @command
    def initiate(self) -> None:
        """Start the source-measure cycles of the trigger model."""
        self.port.write(":INITiate")

    @command
    def set_sweep_start(self, source: Source, sweep_start: float) -> None:
        """Set the start level of a sweep of the given source, in V or A."""
        self.port.write(f":SOURce:{source}:STARt {sweep_start}")

    @command
    def set_sweep_stop(self, source: Source, sweep_stop: float) -> None:
        """Set the stop level of a sweep of the given source, in V or A."""
        self.port.write(f":SOURce:{source}:STOP {sweep_stop}")

    @command
    def set_sweep_step(self, source: Source, sweep_step: float) -> None:
        """Set the step width of a sweep of the given source, in V or A."""
        self.port.write(f":SOURce:{source}:STEP {sweep_step}")

    @command
    def set_sweep_spacing(self, sweep_spacing: SweepSpacing) -> None:
        """Select a linear or logarithmic scale for a sweep defined by its number of points."""
        self.port.write(f":SOURce:SWEep:SPACing {sweep_spacing}")

    @command
    def set_sweep_points(self, sweep_points: int) -> None:
        """Set the number of points of a sweep."""
        self.port.write(f":SOURce:SWEep:POINts {sweep_points}")

    @command(returns=("sweep_points",), reads="setpoint")
    def get_sweep_points(self) -> int:
        """Return the number of points of the configured sweep."""
        return int(self.port.query(":SOURce:SWEep:POINts?"))

    @command
    def set_sweep_ranging(self, sweep_ranging: SweepRanging) -> None:
        """Select how the source range is chosen during a sweep."""
        self.port.write(f":SOURce:SWEep:RANGing {sweep_ranging}")

    @command
    def set_source_list(self, source: Source, source_list: list[float]) -> None:
        """Set the levels of a source list of the given source, in V or A."""
        values = ",".join(str(value) for value in source_list)
        self.port.write(f":SOURce:LIST:{source} {values}")

    @command
    def set_trigger_count(self, trigger_count: TriggerCount) -> None:
        """Set how many source-measure cycles one start runs."""
        self.port.write(f"TRIGger:COUNt {trigger_count}")

    @command
    def set_trigger_delay(self, trigger_delay: Delay) -> None:
        """Set the delay of the trigger layer before each source-measure cycle."""
        self.port.write(f":TRIGger:DELay {trigger_delay}")

    @command
    def set_voltage(self, voltage: SourceVoltage) -> None:
        """Set the level of the fixed voltage source."""
        self.port.write(f":SOURce:VOLTage:LEVel {voltage}")

    @command
    def set_current(self, current: SourceCurrent) -> None:
        """Set the level of the fixed current source."""
        self.port.write(f":SOURce:CURRent:LEVel {current}")

    @command(returns=("voltage",), warnings="Reconfigures the measurement (:CONFigure) and switches the output on.")
    def measure_voltage(self) -> Volts:
        """Measure the voltage once with :MEASure:VOLTage:DC?."""
        return float(self.port.query(":MEASure:VOLTage:DC?"))

    @command(returns=("current",), warnings="Reconfigures the measurement (:CONFigure) and switches the output on.")
    def measure_current(self) -> Amperes:
        """Measure the current once with :MEASure:CURRent:DC?."""
        return float(self.port.query(":MEASure:CURRent:DC?"))

    @command(returns=("resistance",), warnings="Reconfigures the measurement (:CONFigure) and switches the output on.")
    def measure_resistance(self) -> Ohms:
        """Measure the resistance once with :MEASure:RESistance?."""
        return float(self.port.query(":MEASure:RESistance?"))

    @command(returns=("reading",))
    def read_measurement(self) -> float:
        """Trigger a source-measure cycle with :READ? and return the first value of the reading."""
        raw = self.port.query(":READ?")
        for token in raw.replace(",", " ").split():
            with contextlib.suppress(ValueError):
                return float(token)
        msg = f"Could not parse a numeric measurement from the response '{raw}'"
        raise RuntimeError(msg)

    @command(kind="run")
    def wait_for_complete(self, timeout: Seconds = 10.0) -> None:
        """Wait until the instrument has worked through all commands sent so far (*OPC?).

        Switching the output on or working through *RST and a configuration can keep the instrument busy for longer
        than the port timeout, so the answer is awaited without re-sending the query.
        """
        self.query_and_wait("*OPC?", time.monotonic() + timeout)

    # --- Helpers ---

    def convert_parameters(self) -> None:
        """Convert and check the GUI parameters that apply_gui_parameters stored."""
        parameters = self.gui_parameters

        sweep_mode = parameters.get("SweepMode", "None")
        if sweep_mode not in SWEEP_MODES:
            msg = f"SweepMode '{sweep_mode}' is not supported. Choose one of: {', '.join(SWEEP_MODES)}."
            raise ValueError(msg)
        self.source_function = SWEEP_MODES[sweep_mode]

        self.compliance = self.convert_number(parameters.get("Compliance", 0.0), "Compliance")
        self.current_measurement_range = parameters.get("Range", AUTO)
        self.voltage_measurement_range = parameters.get("RangeVoltage", AUTO)

        speed = parameters.get("Speed", "Medium")
        if speed in SPEEDS:
            self.speed = SPEEDS[speed]
        else:
            try:
                self.speed = float(speed)
            except (TypeError, ValueError):
                msg = f"Speed '{speed}' is not supported. Choose one of: {', '.join(SPEEDS)}."
                raise ValueError(msg) from None

        averages = self.convert_number(parameters.get("Average", 1), "Average")
        if not 1 <= averages <= MAX_AVERAGE:
            msg = f"Invalid average: {averages}. Averages must be between 1 and {MAX_AVERAGE}."
            raise ValueError(msg)
        self.averages = int(averages)

        source_delay = str(parameters.get("Source delay in s", AUTO)).strip()
        if source_delay.lower() == AUTO.lower():
            self.source_delay = None
            self.source_delay_seconds = 0.0
        else:
            try:
                self.source_delay = float(source_delay)
            except ValueError:
                msg = f"Invalid source delay: '{source_delay}'. Use 'Auto' or a number of seconds."
                raise ValueError(msg) from None
            if not 0.0 <= self.source_delay <= MAX_DELAY:
                msg = f"Source delay must be between 0 and {MAX_DELAY} s, not {self.source_delay} s."
                raise ValueError(msg)
            self.source_delay_seconds = self.source_delay

        if self.list_mode:
            self.convert_list_parameters()

    def convert_list_parameters(self) -> None:
        """Convert and check the parameters of the list mode."""
        parameters = self.gui_parameters

        self.list_type = parameters.get("ListSweepType", "Sweep")
        if self.list_type not in LIST_TYPES:
            msg = f"ListSweepType '{self.list_type}' is not supported. Choose one of: {', '.join(LIST_TYPES)}."
            raise ValueError(msg)

        if self.list_type == "Sweep":
            self.list_start = self.convert_number(parameters.get("ListSweepStart", 0.0), "ListSweepStart")
            self.list_end = self.convert_number(parameters.get("ListSweepEnd", 1.0), "ListSweepEnd")
            self.list_step_points_type = parameters.get("ListSweepStepPointsType", "Step width:")
            if self.list_step_points_type not in STEP_POINTS_TYPES:
                msg = (
                    f"ListSweepStepPointsType '{self.list_step_points_type}' is not supported. "
                    f"Choose one of: {', '.join(STEP_POINTS_TYPES)}."
                )
                raise ValueError(msg)
            self.list_step_points_value = self.convert_number(
                parameters.get("ListSweepStepPointsValue", 0.0),
                "ListSweepStepPointsValue",
            )
            if (
                STEP_POINTS_TYPES[self.list_step_points_type] is not None
                and not self.list_step_points_value.is_integer()
            ):
                msg = f"The number of sweep points must be a whole number, not {self.list_step_points_value}."
                raise ValueError(msg)

        else:  # Custom
            text = parameters.get("ListSweepCustomValues", "")
            self.list_custom_values = []
            for value in (v.strip() for v in text.split(",")):
                try:
                    self.list_custom_values.append(float(value))
                except ValueError:
                    msg = f"Invalid custom list value: '{value}' is not a number"
                    raise ValueError(msg) from None
            if len(self.list_custom_values) > MAX_LIST_POINTS:
                msg = f"Too many points in custom list: {len(self.list_custom_values)}. Maximum is {MAX_LIST_POINTS}."
                raise ValueError(msg)

        self.list_hold_time = self.convert_number(parameters.get("ListSweepHoldtime", 0.1), "ListSweepHoldtime")
        self.list_delay_time = self.convert_number(parameters.get("ListSweepDelaytime", 0.1), "ListSweepDelaytime")

    @staticmethod
    def convert_number(value: Any, name: str) -> float:  # noqa: ANN401 - a GUI value of any type
        """Convert a GUI value to a finite float, or raise a message naming the field."""
        try:
            number = float(value)
        except (TypeError, ValueError):
            msg = f"{name} must be a number, not '{value}'."
            raise ValueError(msg) from None
        if not math.isfinite(number):
            msg = f"{name} must be a finite number, not {number}."
            raise ValueError(msg)
        return number

    # check_driver: ignore DC004 - maps a Range option of the GUI to the decorated range commands
    def set_current_measurement_range(self, range_value: str = AUTO) -> None:
        """Set the current measurement range from a Range option of the GUI.

        "Auto" autoranges across all ranges, "Auto - Limited <range>" autoranges but never switches below <range>, and
        any plain range fixes the measurement range.
        """
        if range_value == AUTO:
            self.set_current_measure_autorange(current_measure_autorange=True)
            # Drop a lower limit that an earlier configure() may have left on the instrument.
            self.set_current_autorange_lower_limit(LOWEST_CURRENT_RANGE)
        elif range_value in AUTORANGE_LIMITS:
            self.set_current_measure_autorange(current_measure_autorange=True)
            self.set_current_autorange_lower_limit(AUTORANGE_LIMITS[range_value])
        elif range_value in CURRENT_RANGES:
            self.set_current_measure_range(CURRENT_RANGES[range_value])
        else:
            msg = f"Invalid current range: {range_value}. Valid ranges are: {CURRENT_RANGE_OPTIONS}"
            raise ValueError(msg)

    # check_driver: ignore DC004 - maps a RangeVoltage option of the GUI to the decorated range commands
    def set_voltage_measurement_range(self, range_value: str = AUTO) -> None:
        """Set the voltage measurement range from a RangeVoltage option of the GUI."""
        if range_value == AUTO:
            self.set_voltage_measure_autorange(voltage_measure_autorange=True)
        elif range_value in VOLTAGE_RANGES:
            self.set_voltage_measure_range(VOLTAGE_RANGES[range_value])
        else:
            msg = f"Invalid voltage range: {range_value}. Valid ranges are: {VOLTAGE_RANGE_OPTIONS}"
            raise ValueError(msg)

    def configure_measurement_buffer(self) -> None:
        """Prepare the one-reading buffer that measure() stores into.

        The feed cannot be changed while storage is active (manual 17-101), so storage is disabled first.
        """
        self.set_buffer_control("NEVer")
        self.set_buffer_feed("SENSe1")  # store raw readings, not Calc results
        self.set_buffer_size(1)
        self.clear_buffer()

    def configure_filters(self, repeat_count: int = 1) -> None:
        """Average with the repeat filter only; switch the auto, median and moving filters off.

        After *RST the auto filter is on and runs a median filter on the pA ranges (manual tables 6-5 to 6-7). A new
        source level in fixed source mode does not reset the filter stacks (manual 6-9), so the median returns the
        reading of the previous point: the first point after a range change is measured twice and the following points
        lag one step behind until the next range change. The moving filter mixes earlier points in the same way. The
        repeat filter only averages conversions of the present reading, which is what a sweep needs.
        """
        # Switching the auto filter off keeps the counts it chose for the present range, so set every stage afterwards.
        self.set_auto_filter(auto_filter=False)
        self.set_median_filter(median_filter=False)
        self.set_moving_filter(moving_filter=False)
        if repeat_count > 1:
            self.set_repeat_filter_count(repeat_count)
            self.set_repeat_filter(repeat_filter=True)
        else:
            self.set_repeat_filter(repeat_filter=False)

    # check_driver: ignore DC004 - a part of configure(), which sends the list mode settings
    def configure_list_mode(self) -> None:
        """Configure the sweep or the source list that one start of the trigger model runs through."""
        source: SourceFunction = "VOLTage" if self.source_function == "VOLTage" else "CURRent"

        if self.list_type == "Sweep":
            # Some devices take longer than 1s to set up the list parameters
            # Add some queries to prevent stacking commands surpass the timeout
            self.set_source_mode(source, "SWEep")
            self.wait_for_complete()

            self.set_sweep_start(source, self.list_start)
            self.set_sweep_stop(source, self.list_end)
            self.wait_for_complete()

            spacing = STEP_POINTS_TYPES[self.list_step_points_type]
            if spacing is None:
                self.set_sweep_step(source, self.list_step_points_value)
            else:
                self.set_sweep_spacing(spacing)
                self.set_sweep_points(int(self.list_step_points_value))

            number_of_points = self.get_sweep_points()

        else:  # Custom
            self.set_source_mode(source, "LIST")
            number_of_points = len(self.list_custom_values)
            self.set_source_list(source, self.list_custom_values)

        self.set_sweep_ranging("AUTO")
        self.set_trigger_count(number_of_points)

        # Store the expected sweep duration for the timeout guard in wait_for_list_complete.
        expected_time_per_point = self.speed / LINE_FREQUENCY

        if self.list_delay_time:
            self.set_source_delay(self.list_delay_time)
            expected_time_per_point += self.list_delay_time

        if self.list_hold_time:
            self.set_trigger_delay(self.list_hold_time)
            expected_time_per_point += self.list_hold_time
        else:
            # The manual lists no AUTO for :TRIGger:DELay (17-105), so the instrument probably rejects this command.
            # It is kept as the released version sends it until it is checked on an instrument.
            self.port.write(":TRIGger:DELay AUTO")

        self.list_expected_time = number_of_points * expected_time_per_point

    # check_driver: ignore DC004 - helper that waits for an answer without re-sending the query
    def query_and_wait(self, command: str, deadline: float, min_fields: int = 1) -> str | None:
        """Send a query once and wait for a complete answer. Returns None if the run was stopped.

        The query is deliberately not re-sent while an answer is still outstanding. The instrument
        answers every copy of a query it receives, so re-sending one that is merely slow leaves the
        extra answers queued, and a later read then returns one of them instead of what it asked
        for - which is how a ':TRACe:DATA?' came back as '1' and broke the parsing.

        Only the read is retried, so a run stays abortable while the instrument is busy with a long
        source-delay-plus-measure cycle, during which it does not answer queries at all.
        """
        self.port.write(command)

        answer = ""
        while not self.is_run_stopped():
            # A read that times out raises; not answered yet means waiting is correct here, re-sending is not.
            with contextlib.suppress(Exception):
                answer += self.port.read()

            if answer.strip() and answer.count(",") >= min_fields - 1:
                return answer

            if time.monotonic() > deadline:
                msg = f"No complete answer to '{command}' within the timeout"
                raise TimeoutError(msg)
            time.sleep(0.1)

        return None

    def wait_for_list_complete(self) -> None:
        """Wait until the list sweep has finished or the run is stopped.

        The instrument answers *OPC? only once the sweep is done. The query is sent once and only the read is retried
        (see query_and_wait): re-sending it after every port timeout made the instrument answer each copy later, and
        FETCh? then read one of these answers instead of the sweep data.
        """
        max_wait = self.list_expected_time * 3 + 30  # allow 3x expected time plus a fixed 30 s margin
        try:
            self.query_and_wait("*OPC?", time.monotonic() + max_wait)
        except TimeoutError:
            msg = f"List sweep did not complete within {max_wait:.0f} s (expected ~{self.list_expected_time:.1f} s)"
            raise TimeoutError(msg) from None
