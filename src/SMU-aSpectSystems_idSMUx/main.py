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
# * Module: SMU
# * Instrument: aSpectSystems idSMU modules

from __future__ import annotations

import time
from typing import Annotated, Literal

import numpy as np
from pysweepme.commands import Label, Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

# Note: When changing SweepMe! driver versions, the aspectdeviceengine is not imported again
# and the driver will not work with the correct aspectdeviceengine version.
# So far, only restarting SweepMe! after selecting the correct driver version helps.
from aspectdeviceengine.enginecore import (  # noqa: E402
    CurrentRange,
    IdSmuServiceRunner,
    ListSweep,
    ListSweepChannelConfiguration,
    MeasurementMode,
    SmuCurrentRange,
)

MAX_LIST_POINTS = 52
"""Maximum number of points of a list sweep on the device."""

Volts = Annotated[float, Unit("V")]
Amperes = Annotated[float, Unit("A")]
Microseconds = Annotated[int, Unit("µs"), Label("Delay")]
SampleCount = Literal[1, 16, 256, 4096, 65536]
Speed = Literal["Very fast", "Fast", "Medium", "Slow", "Very slow"]
SmuRangeName = Literal["5 µA - idSMU2", "20 µA - idSMU2", "200 µA - idSMU2", "2 mA - id SMU2", "70 mA - idSMU2"]


class Device(EmptyDevice):
    """Driver for the aSpectSystems idSMU modules."""

    def __init__(self) -> None:  # noqa: PLR0915
        """Initialize the Driver."""
        EmptyDevice.__init__(self)

        self.shortname = "idSMUx"

        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]

        # Communication Parameters
        self.identifier: str = ""
        self.service_identifier: str = "idSMUx_service"
        """Key in device_communication under which all channels share the one service runner of all boards."""
        self.board_identifier: str = ""
        """Key in device_communication under which all modules of one board share the board model.

        A board (e.g. 'M1') can carry several idSMU2 modules ('M1.S1', 'M1.S2'). They are reached through one USB
        handle, so the board is opened only once. The key therefore names the board, not the module. The service of
        all boards is shared under 'service_identifier'.
        """
        self.board_id: str = ""
        self.channel_name: str = ""
        """The channel can be given a custom name, which is used to set the mode and readout data in list mode."""

        self.srunner: IdSmuServiceRunner = None
        self.counted_service_entry: dict | None = None
        """The shared service entry in which this channel was counted as user in 'connect', None if not counted.

        A channel is counted only once until 'disconnect', also if 'connect' is called repeatedly. Only a counted
        channel may decrease the count in 'disconnect'; SweepMe! also calls 'disconnect' for a channel whose 'connect'
        failed before it was counted. The entry itself is stored instead of a flag, so that a channel is counted again
        in a new entry after 'device_communication' was cleared.
        """
        self.board_model: object = None
        """The IdSmuBoardModel of the aspectdeviceengine."""
        self.smu: object = None
        """The IdSmu2DeviceModel of the aspectdeviceengine."""
        self.channel: object = None
        """The AD5522ChannelModel of the aspectdeviceengine."""

        # Measurement Parameters
        self.channels: list = [1, 2, 3, 4]
        self.channel_number: int = 1
        self.source_identifier: str = "Voltage in V"
        self.source_mode: str = "Voltage"
        self.protection: float = 0.1
        self.average: int = 1
        self.list_mode: bool = False

        # GUI values as given, converted in '_convert_gui_parameters'
        self.compliance_value: str | float = 0.1
        self.range_label: str = "Auto"
        self.list_sweep_parameters: dict = {}

        self.sweep: ListSweep = None

        self.current_ranges = {
            "Auto": "Auto",
            "5 µA - idSMU2": CurrentRange.Range_5uA,
            "20 µA - idSMU2": CurrentRange.Range_20uA_SMU,
            "200 µA - idSMU2": CurrentRange.Range_200uA_SMU,
            "2 mA - id SMU2": CurrentRange.Range_2mA_SMU,
            "70 mA - idSMU2": CurrentRange.Range_70mA_SMU,
            "5 µA - DPS": CurrentRange.Range_5uA,
            "25 µA - DPS": CurrentRange.Range_25uA_DPS,
            "250 µA - DPS": CurrentRange.Range_250uA_DPS,
            "2.5 mA - DPS": CurrentRange.Range_2500uA_DPS,
            "25 mA - DPS": CurrentRange.Range_25mA_DPS,
            "500 mA - DPS": CurrentRange.Range_500mA_DPS,
            "1200 mA - DPS": CurrentRange.Range_1200mA_DPS,
        }

        self.current_range: CurrentRange = CurrentRange.Range_70mA_SMU

        # Current ranges of the idSMU2 from small to large: full scale in A, range to set, range reported by the channel
        self.smu_current_ranges: list[tuple[float, CurrentRange, SmuCurrentRange]] = [
            (5e-6, CurrentRange.Range_5uA, SmuCurrentRange.Range_5uA),
            (20e-6, CurrentRange.Range_20uA_SMU, SmuCurrentRange.Range_20uA),
            (200e-6, CurrentRange.Range_200uA_SMU, SmuCurrentRange.Range_200uA),
            (2e-3, CurrentRange.Range_2mA_SMU, SmuCurrentRange.Range_2mA),
            (70e-3, CurrentRange.Range_70mA_SMU, SmuCurrentRange.Range_70mA),
        ]

        self.select_range_from_value: bool = False
        """Whether 'apply' selects the current range from the set value, see 'apply_current'."""

        # Only 2**n values are allowed
        self.speed_options = {
            "Very fast": 2**0,  # 1
            "Fast": 2**4,  # 16
            "Medium": 2**8,  # 256
            "Slow": 2**12,  # 4096
            "Very slow": 2**16,  # 65536
        }
        self.speed: str = "Medium"

        # Output ranges
        self.v_min: float = -11
        self.v_max: float = 11
        self.i_min: float = -0.075
        self.i_max: float = 0.075

        # List Mode Parameters
        self.list_sweep_values: list[float] = []
        self.list_delay_time: int = 100_000
        """Delay between setting a list sweep value and measuring it, in µs as expected by the engine."""

        self.is_list_sweep: bool = False
        """Whether the user selected 'List sweep' as sweep value for this channel.

        This is only the user's selection taken from the GUI parameters. The resulting role in the list sweep is
        derived from it in 'initialize', where all channels of the module are known.
        """

        self.list_role: str = "None"
        """The role of the channel in the list sweep. Possible values:
            'List master' : The first channel that registers as list mode. It sets up the list sweep and runs the
            measurement.
            'List creator': If another channel also runs a list sweep, this channel creates its own list sweep
            configuration which is run in parallel.
            'List receiver': If the channel applies only single values but another channel runs list mode, this channel
            is read out in parallel by the list master.
            'None': No channel is using list mode.
        """

        # Measured values
        self.v: float = 0
        self.i: float = 0
        self.t: float = 0

        # Switch on async readout during measure phase
        # This will read out multiple channels in parallel without blocking
        self.use_async_readout: bool = True

        self.identifier_channel_names: str = "Active channel names"
        """Key under which the names of all active channels of a module are shared via device_communication."""

        self._compliance_by_mode: dict[str, float | None] = {"Voltage": None, "Current": None}
        """Compliance per source mode, set with 'set_compliance'.

        The clamp of the channel is symmetric and has a different meaning in each mode: it is a current limit in A
        while voltage is forced and a voltage limit in V while current is forced. A value is therefore never carried
        over from one mode to the other.
        """

        self.identifier_autorange_channels: str = "Autorange channels"
        """Key under which the channels with explicit autoranging are shared via device_communication.

        In async readout, one channel measures all channels of the module. It must autorange all of them before the
        measurement starts, see 'autorange_active_channels'.
        """

    @staticmethod
    def find_ports() -> list:
        """Return a list of connected devices."""
        srunner = IdSmuServiceRunner()
        service = srunner.get_idsmu_service()

        service.detect_devices()

        board_addresses = service.get_board_addresses()

        ports = []
        for board_address in board_addresses:
            board = service.get_board(board_address)
            all_ids = board.get_all_hardware_ids()
            ports += [x for x in all_ids if "C" in x]

        # Always shut down the service runner
        srunner.shutdown()

        # returns list with strings like ["M1.S1.C1", M1.S1.C2", ... ]
        return ports

    def update_gui_parameters(self, parameters: dict) -> dict:
        """Return the GUI parameters of the driver. They do not depend on the present selection."""
        del parameters
        return {
            "SweepMode": ["Voltage in V", "Current in A"],
            "RouteOut": ["Front"],
            "Compliance": 0.07,
            "Range": list(self.current_ranges),
            "Speed": list(self.speed_options),
            "CheckPulse": False,
            # List Mode Parameters
            "ListSweepCheck": False,
            "ListSweepType": ["Sweep", "Custom"],
            "ListSweepStart": 0.0,
            "ListSweepEnd": 1.0,
            "ListSweepStepPointsType": ["Step width:", "Points (lin.):", "Points (log.):"],
            "ListSweepStepPointsValue": 0.1,
            "ListSweepDual": False,
            "ListSweepDelaytime": 0.0,
        }

    def apply_gui_parameters(self, parameters: dict) -> None:
        """Store the GUI parameters. They are converted in '_convert_gui_parameters'."""
        self.variables = ["Voltage", "Current"]
        self.units = ["V", "A"]
        self.plottype = [True, True]
        self.savetype = [True, True]
        self.source_identifier = parameters.get("SweepMode", "Voltage in V")

        self.compliance_value = parameters.get("Compliance", 0.07)
        self.channel_name = parameters.get("Port", "")
        self.board_id = self.channel_name[:-3]
        self.identifier = "idSMUx_" + self.board_id
        self.board_identifier = "idSMUx_board_" + self.channel_name.split(".")[0]

        self.range_label = parameters.get("Range", "Auto")
        self.speed = parameters.get("Speed", self.speed)

        # List Mode Parameters
        # "SweepValue" is not defined when the driver is used with pysweepme.
        sweep_value = parameters.get("SweepValue")

        # Only the user's selection is stored here. The list role is derived in 'initialize', because
        # 'apply_gui_parameters' is called again on 'reconfigure' while 'initialize' is not. Deriving the role
        # here would promote a channel that was demoted to 'List creator' back to 'List master'.
        self.is_list_sweep = sweep_value == "List sweep"
        self.list_sweep_parameters = dict(parameters) if self.is_list_sweep else {}
        if self.is_list_sweep:
            # Add time stamps to return values
            self.variables.append("Time stamp")
            self.units.append("s")
            self.plottype.append(True)
            self.savetype.append(True)

    def _convert_gui_parameters(self) -> None:
        """Convert the stored GUI parameters. Called by 'initialize' and by 'configure', which runs on 'reconfigure'."""
        self.protection = float(self.compliance_value)
        self.current_range = self.current_ranges[self.range_label]
        if self.is_list_sweep:
            self.handle_list_sweep_parameter(self.list_sweep_parameters)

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
            self.list_sweep_values = np.array([float(value) for value in custom_values.split(",")])

        else:
            msg = f"Unknown list sweep type: {list_sweep_type}"
            raise ValueError(msg)

        # Add the returning values in reverse order to the list
        if parameter.get("ListSweepDual", False):
            self.list_sweep_values = np.append(self.list_sweep_values, self.list_sweep_values[::-1])

        if len(self.list_sweep_values) > MAX_LIST_POINTS:
            msg = f"Number of points {len(self.list_sweep_values)} is too high. Maximum is {MAX_LIST_POINTS}."
            raise ValueError(msg)

        self.list_delay_time = round(float(parameter.get("ListSweepDelaytime", 0.0)) * 1e6)  # s in GUI, µs in engine

    def connect(self) -> None:
        """Connect to the SMU and resolve the board, module and channel of the port.

        Resolving the channel here makes the communication commands, used e.g. by the SweepMe! Instrument Control,
        work without 'initialize', which that tool never runs.
        """
        # Only the first channel of a board opens the service, see '_resolve_channel'.
        self._resolve_channel()

    def disconnect(self) -> None:
        """Terminate the connection to the SMU."""
        # The service is shared by all channels of all boards. The last channel that disconnects shuts it down, so that
        # no channel is left with a handle that was closed by another one. A channel whose 'connect' failed before it
        # was counted shuts the service down only if no counted channel uses it, e.g. if it created the service itself.
        # Once the service is shut down, its entry is removed, so it is never shut down twice.
        service_shared = self.device_communication.get(self.service_identifier)
        if service_shared is not None:
            if self.counted_service_entry is service_shared:
                service_shared["Users"] = service_shared.get("Users", 1) - 1
            if service_shared.get("Users", 0) <= 0:
                runner = service_shared.get("Runner")
                del self.device_communication[self.service_identifier]
                for key in [k for k in self.device_communication if str(k).startswith("idSMUx_board_")]:
                    del self.device_communication[key]
                if runner is not None:
                    runner.shutdown()
        self.counted_service_entry = None
        self.srunner = None
        if self.identifier in self.device_communication:
            del self.device_communication[self.identifier]
        self.channel = None
        self.smu = None
        self.board_model = None

    def initialize(self) -> None:
        """Initialize the boards or receive initialized boards from other driver.

        The board model, resolved in 'connect', is shared under 'board_identifier'. The entry of the idSMU2 module
        under 'identifier' contains the following elements:
            - "List master": str, The name of channel that runs the list sweep.
            - "List receivers": list[str], List of names of all other channels should be measured in parallel.
            - "List creators": dict[str, ListSweepChannelConfiguration], Dictionary with channel name as key and
            ListSweepChannelConfiguration as value.
            - "List length": int, Number of points in the list sweep.
            - "List results": dict[str, list[float], Dictionary with channel name as key and list of measured values as
            value.
        """
        self.source_mode = "Voltage" if self.source_identifier.startswith("Voltage") else "Current"
        self._convert_gui_parameters()

        # Board and channel were resolved in 'connect', which also registered the board under 'board_identifier'.
        # The entry of the module collects the list sweep and readout roles of its channels.
        self.device_communication.setdefault(self.identifier, {})

        # The engine is asked for firmware version and hardware id at the start of each run, as before.
        self.smu.get_firmware_version()
        self.smu.get_hardware_id()

        # The role is derived anew in every run: 'device_communication' is cleared when a run starts, while the
        # driver instance and thus a role from a previous run survive.
        self.list_role = "None"

        # If this channel should run the list sweep, register it as 'List master'
        # Checking if the list receiver should be used will be done in 'configure' after all channels are initialized
        if self.is_list_sweep:
            if "List master" in self.device_communication[self.identifier]:
                # If another channel already runs a list sweep, this channel creates it own list config and passes it
                self.list_role = "List creator"

            else:
                self.list_role = "List master"
                self.device_communication[self.identifier].update(
                    {
                        "List master": self.channel_name,
                        "List receivers": [],
                        "List creators": {},
                        "List length": len(self.list_sweep_values),
                        "List results": {},
                    },
                )

    def configure(self) -> None:  # noqa: C901, PLR0912
        """Set compliance, current range, speed, and list mode."""
        self._convert_gui_parameters()

        # The engine resets the clamps to its defaults (±70 mA when forcing voltage, ±10 V when forcing current)
        # whenever the channel changes between forcing voltage and current, i.e. with the first value set in the
        # other mode (tested 09-2026). The channel is put into its mode first, so that the compliance set below is
        # not lost at the first 'apply'. With the output on ('reconfigure' during a run), the mode cannot have
        # changed and the output must not be touched.
        if not self.channel.enabled:
            if self.source_mode == "Voltage":
                self.channel.voltage = 0.0
            else:
                self.channel.current = 0.0

        # Protection
        self.set_compliance(self.protection)

        # Current Range
        # A registered list master makes every channel of the module take part in the list sweep, see below.
        is_in_list_sweep = "List master" in self.device_communication[self.identifier]

        # The explicit autoranging in 'measure' is skipped for list sweeps, as the sweep runs on the device. The
        # internal autoranging is the only autoranging in this case. Otherwise it is not needed and is disabled,
        # as it costs ~10% speed.
        self.channel.autorange = self.current_range == "Auto" and is_in_list_sweep
        if self.current_range != "Auto":
            self.board_model.set_current_ranges(self.current_range, [self.channel.name])

        # A current source knows its current before it is measured, so the range is selected in 'apply' instead of
        # being found by the explicit autoranging in 'measure'.
        self.select_range_from_value = (
            self.current_range == "Auto" and not is_in_list_sweep and self.source_mode == "Current"
        )
        # On 'reconfigure' during a run, e.g. from a fixed range to 'Auto', 'apply' is not called again as long as the
        # value does not change, so the range for the present value is selected here. Only with the output on: at
        # the start of a run, 'self.value' is left from the previous run, possibly in the other unit.
        if self.select_range_from_value and self.channel.enabled and self.value is not None:
            self.apply_current(float(self.value))

        # Speed/integration
        self.set_speed(self.speed)

        # Get output ranges
        self.v_min, self.v_max, self.i_min, self.i_max = self.channel.output_ranges

        # If another channel runs a list sweep, this channel must be a list receiver
        if is_in_list_sweep:
            # Set the measurement mode - also for the list master itself
            # Maybe this can be done simpler, but it works
            measurement_mode = MeasurementMode.isense if self.source_mode == "Voltage" else MeasurementMode.vsense
            self.board_model.set_measurement_modes(measurement_mode, [self.channel_name])

            if self.list_role == "List creator":
                # Check if the number of list points matches the list master
                list_length = self.device_communication[self.identifier]["List length"]
                if list_length != len(self.list_sweep_values):
                    msg = (
                        f"Number of list sweep points {list_length} does not match the number of points of the list "
                        f"master: {len(self.list_sweep_values)}. Use the same number of points when combining list "
                        f"mode for multiple channels!"
                    )
                    raise ValueError(msg)

                # If another channel runs a list sweep, this channel must provide a list sweep configuration
                config = ListSweepChannelConfiguration()
                config.set_force_values(self.list_sweep_values)
                self.device_communication[self.identifier]["List creators"][self.channel_name] = config

            elif self.list_role not in ("List master", "List creator"):
                self.list_role = "List receiver"
                # again, 'configure' can be called repeatedly, so the channel must not be registered twice
                list_receivers = self.device_communication[self.identifier]["List receivers"]
                if self.channel_name not in list_receivers:
                    list_receivers.append(self.channel_name)

        # handling to read multiple channels in spotwise measurements
        # Registration must be idempotent: SweepMe! can call 'configure' again without a preceding 'unconfigure',
        # e.g. when a parameter such as the compliance is changed during a measurement. Registering the channel
        # twice would shift the roles of all channels, see 'is_retrieving_data'.
        active_channel_names = self.device_communication[self.identifier].setdefault(self.identifier_channel_names, [])

        # adding channel name as the SMU gets active
        if self.channel.name not in active_channel_names:
            active_channel_names.append(self.channel.name)

        # A range can change on 'reconfigure', so the channel is registered or removed each time.
        # List sweeps rely on the internal autoranging, see above.
        autorange_channels = self.device_communication[self.identifier].setdefault(
            self.identifier_autorange_channels,
            {},
        )
        if self.current_range == "Auto" and not is_in_list_sweep and not self.select_range_from_value:
            autorange_channels[self.channel.name] = self.channel
        else:
            autorange_channels.pop(self.channel.name, None)

    def unconfigure(self) -> None:
        """Removing channel name if the SMU is no longer active."""
        active_channel_names = self.device_communication[self.identifier].get(self.identifier_channel_names, [])
        if self.channel.name in active_channel_names:
            active_channel_names.remove(self.channel.name)

        self.device_communication[self.identifier].get(self.identifier_autorange_channels, {}).pop(
            self.channel.name,
            None,
        )

    # check_driver: ignore DC004 - a helper of the semantic functions, not a command
    def is_retrieving_data(self) -> bool:
        """Check whether this channel measures and retrieves the data on behalf of all channels of the module.

        The first registered channel takes this role. The role is derived on demand instead of being stored during
        'configure' so that it passes on automatically when that channel is unconfigured while others keep measuring.
        """
        active_channel_names = self.device_communication[self.identifier].get(self.identifier_channel_names, [])
        return active_channel_names[:1] == [self.channel.name]

    def poweron(self) -> None:
        """Enable the channel."""
        self.set_output(True)

    def poweroff(self) -> None:
        """Disable the channel."""
        self.set_output(False)

    def apply(self) -> None:
        """Set the voltage or current on the SMU."""
        self.value = float(self.value)

        if self.source_mode == "Voltage":
            if self.value > self.v_max or self.value < self.v_min:
                msg = f"Voltage {self.value} V out of range {self.v_min} V to {self.v_max} V"
                raise ValueError(msg)
            self.channel.voltage = float(self.value)

        elif self.source_mode == "Current":
            if self.value > self.i_max or self.value < self.i_min:
                msg = f"Current {self.value} A out of range {self.i_min} A to {self.i_max} A"
                raise ValueError(msg)
            if self.select_range_from_value:
                self.apply_current(self.value)
            else:
                self.channel.current = float(self.value)

        else:
            msg = "Unknown source mode"
            raise Exception(msg)

    def apply_current(self, current: float) -> None:
        """Set the current together with the smallest current range that can deliver it.

        With the internal autoranging disabled, setting the current does not change the range. The current would be
        forced in the range of the previous point until the explicit autoranging in 'measure' corrects it: a too small
        range clips the current at its full scale, a too large one cannot resolve small currents (several µA instead
        of 1 µA in the 70 mA range).

        The range is switched before the current is set. The engine rescales the forced current on a range switch
        (tested 09-2026), so the output stays between the old and the new current meanwhile: a larger range keeps the
        old current, a smaller one clips it at its full scale. The ranges deliver their full scale and a few percent
        more, so no margin is needed.
        """
        _, new_range, new_smu_range = next(
            (entry for entry in self.smu_current_ranges if abs(current) <= entry[0]),
            self.smu_current_ranges[-1],
        )
        if self.channel.current_range != new_smu_range:
            self.board_model.set_current_ranges(new_range, [self.channel.name])
        self.channel.current = current

    def measure(self) -> None:
        """Read the voltage and current from the SMU."""
        if self.list_role == "List master":
            self.run_list_sweep()
            return

        if self.list_role in ("List receiver", "List creator"):
            # as list receiver or creator, the measurement is started by the list master
            return

        if self.use_async_readout:
            if self.is_retrieving_data():
                active_channel_names = self.device_communication[self.identifier][self.identifier_channel_names]

                # The measurement started below covers all channels, so all of them must be autoranged first.
                self.autorange_active_channels(active_channel_names)

                self.board_model.set_measurement_modes(MeasurementMode.vsense, active_channel_names)
                self.future_v = self.smu.measure_channels_async(
                    sample_count=self.speed_options[self.speed],
                    repetitions=1,
                    channel_numbers=active_channel_names,
                    wait_for_trigger=False,
                )

                self.board_model.set_measurement_modes(MeasurementMode.isense, active_channel_names)
                self.future_i = self.smu.measure_channels_async(
                    sample_count=self.speed_options[self.speed],
                    repetitions=1,
                    channel_numbers=active_channel_names,
                    wait_for_trigger=False,
                )
        else:
            # Explicit autoranging, see 'autorange_active_channels'. A current source got its range in 'apply'.
            if self.current_range == "Auto" and not self.select_range_from_value:
                self.channel.perform_autorange()

            # sleeping is needed as otherwise the GUI thread hardly gets any time to update the GUI
            # this method is not the preferred one but can be used as a workaround or to test things
            time.sleep(0.001)
            self.v = self.channel.voltage
            self.i = self.channel.current

    def autorange_active_channels(self, active_channel_names: list[str]) -> None:
        """Perform the explicit autoranging for every active channel of the module that uses 'Auto'.

        The explicit autoranging before each measurement is needed, because the internal autoranging of the device
        switches the range only when the set value changes. Outside effects that change the current (light, gate
        voltage, temperature etc.) would not trigger it.

        Called by the channel that retrieves the data in async readout. If each channel autoranged itself in its own
        'measure', all channels but the retrieving one would be autoranged only after the common measurement had
        started, i.e. be measured in the range of the previous point. At the start of a run, this is the last range
        of the previous run, which results in a wrong first point (e.g. 70 mA range for a nA current).
        """
        autorange_channels = self.device_communication[self.identifier].get(self.identifier_autorange_channels, {})
        for channel_name in active_channel_names:
            if channel_name in autorange_channels:
                autorange_channels[channel_name].perform_autorange()

    def read_result(self) -> None:
        """Read the results using either async or normal readout."""
        if self.list_role in ("List master", "List receiver", "List creator"):
            return

        if self.use_async_readout:
            if self.is_retrieving_data():
                result_v = self.future_v.get()
                result_i = self.future_i.get()

                if result_v.is_result() and result_i.is_result():
                    self.v = result_v.get_float_values(self.channel_name)[0]
                    self.i = result_i.get_float_values(self.channel_name)[0]
                elif result_v.is_error():
                    msg = "idSMUx: Error during voltage measurement"
                    debug(result_v.to_json())
                    raise Exception(msg)
                elif result_i.is_error():
                    msg = "idSMUx: Error during current measurement"
                    debug(result_i.to_json())
                    raise Exception(msg)
                else:
                    msg = "idSMUx: Unknown error during measurement"
                    raise Exception(msg)

                self.device_communication[self.identifier]["data"] = [result_v, result_i]
            else:
                self.v = self.device_communication[self.identifier]["data"][0].get_float_values(self.channel_name)[0]
                self.i = self.device_communication[self.identifier]["data"][1].get_float_values(self.channel_name)[0]

    def run_list_sweep(self) -> None:
        """Run the list sweep."""
        # Get all channels that should be measured
        list_receivers = self.device_communication[self.identifier]["List receivers"]
        list_creators = self.device_communication[self.identifier]["List creators"]

        # Create list config for master channel
        config = ListSweepChannelConfiguration()
        config.set_force_values(self.list_sweep_values)
        self.sweep = ListSweep(self.smu.name, self.board_model)
        self.sweep.add_channel_configuration(self.channel.name, config)

        # Create only-read list config for all receiver channels
        for receiver in list_receivers:
            receiver_config = ListSweepChannelConfiguration()
            receiver_config.set_constant_force_mode(len(self.list_sweep_values))
            self.sweep.add_channel_configuration(receiver, receiver_config)

        # List creators provide their own config
        for creator, creator_config in list_creators.items():
            self.sweep.add_channel_configuration(creator, creator_config)

        self.sweep.set_measurement_delay(self.list_delay_time)
        self.sweep.run()

        try:
            measurement_result = self.sweep.get_measurement_result(self.channel.name)
        except IndexError as e:
            if str(e) == "invalid map<K, T> key":
                msg = "Error in list readout. Try reducing the number of points if you are using multiple channels."
                raise ValueError(msg) from e
            raise e

        if self.source_mode == "Voltage":
            self.v = config.force_values
            self.i = measurement_result
        else:
            self.v = measurement_result
            self.i = config.force_values

        # Store the results of the other channels in device_communication
        for channel in [*list_receivers, *list_creators.keys()]:
            measurement_results = self.sweep.get_measurement_result(channel)
            self.device_communication[self.identifier]["List results"][channel] = measurement_results

        # The engine returns the time stamps in µs, the driver returns them in s. The list creators read the
        # converted values.
        self.t = self.sweep.timecode * 1e-6
        self.device_communication[self.identifier]["Time stamp"] = self.t

    def call(self) -> list:
        """Return the voltage and current."""
        if self.list_role == "List master":
            return [self.v, self.i, self.t]

        if self.list_role != "None":
            # As list receiver/creator, the measurement data is read out by the List master
            results = self.device_communication[self.identifier]["List results"][self.channel_name]
            time_stamp = self.device_communication[self.identifier]["Time stamp"]

            # Currently, the list mode reads only one parameter, so the source value is used for the other parameter
            if self.list_role == "List creator":
                set_values = self.list_sweep_values
            else:
                set_values = [float(self.value)] * len(results)

            if self.source_mode == "Voltage":
                self.i = results
                self.v = set_values
            else:
                self.v = results
                self.i = set_values

            # Channels that use do not use list mode learn too late that they are list receivers and could return a time
            # stamp.  Hence, the sweep time stamp from list master is returned only for list creators.
            if self.list_role == "List creator":
                return [self.v, self.i, time_stamp]

        return [self.v, self.i]

    """further convenience functions """

    # check_driver: ignore DC020 - released signature, scripts call set_compliance(value, mode="Voltage")
    @command
    def set_compliance(self, value: float, mode: str | None = None) -> None:
        """Set the compliance on the SMU.

        The clamp is symmetric (+-value) and limits the current while voltage is forced and the voltage while current
        is forced. The value is stored per source mode and is applied to the channel at once only for the present
        source mode.

        Args:
            value: Compliance magnitude, in A for the mode 'Voltage' and in V for the mode 'Current'.
            mode: Source mode the value is meant for, 'Voltage' or 'Current'. Defaults to the present source mode.
                Setting the value of the other mode in advance is needed before 'set_voltage' or 'set_current' can
                switch the mode.
        """
        mode = self.source_mode if mode is None else str(mode).strip().capitalize()
        if mode not in self._compliance_by_mode:
            msg = f"Unknown source mode '{mode}'. Allowed: {list(self._compliance_by_mode)}"
            raise ValueError(msg)
        value = float(abs(value))
        self._compliance_by_mode[mode] = value
        if mode == self.source_mode:
            self._apply_clamp(value)

    def _apply_clamp(self, value: float) -> None:
        """Write the symmetric clamp to the channel."""
        self.channel.clamp_high_value = value
        self.channel.clamp_low_value = -value
        self.channel.clamp_enabled = True

    """Communication commands, used e.g. by the SweepMe! Instrument Control.

    The port names the channel (e.g. 'M1.S1.C1'), so the commands take no channel argument. The board and the channel
    are resolved in 'connect', so the commands also work when only 'connect' was run, without 'initialize'.
    """

    def _resolve_channel(self) -> None:
        """Resolve board, module and channel from the port. Called by 'connect'."""
        if not self.channel_name:
            msg = "idSMUx: No port selected, the channel cannot be resolved."
            raise ValueError(msg)

        board_prefix = self.channel_name.split(".")[0]
        """The 'Mx' component of the port, which names the board the channel belongs to."""

        shared = self.device_communication.get(self.board_identifier, {})
        if "Board" in shared:
            # Another channel of the board already opened it. Opening the service a second time would take the USB
            # handle away from it ('INVALID_HANDLE'), so this instance must not touch its own service.
            board_model = shared["Board"]
            if not self._board_has_prefix(board_model, board_prefix):
                msg = f"idSMUx: The shared board does not belong to port {self.channel_name} (board {board_prefix})."
                raise ValueError(msg)
        else:
            # One service serves all boards, because they are reached through the same USB driver. A second service,
            # e.g. one per board, would take the USB handles away from the first one.
            service_shared = self.device_communication.setdefault(self.service_identifier, {})
            if service_shared.get("Runner") is None:
                service_shared["Runner"] = IdSmuServiceRunner()
            self.srunner = service_shared["Runner"]

            service = self.srunner.get_idsmu_service()
            if not service.devices_are_detected():
                service.detect_devices()

            board_model = self._find_board(service, board_prefix)
            self.device_communication.setdefault(self.board_identifier, {})["Board"] = board_model

        self.board_model = board_model
        service_shared = self.device_communication.setdefault(self.service_identifier, {})
        if self.counted_service_entry is not service_shared:
            service_shared["Users"] = service_shared.get("Users", 0) + 1
            self.counted_service_entry = service_shared

        # Detecting alone does not initialize the devices. Without it, firmware commands fail with 'device is not
        # initialized'. The outputs stay switched off.
        if not self.board_model.is_board_initialized():
            self.board_model.initialize_devices(True)

        try:
            self.smu = self.board_model.idSmu2Modules[self.board_id]
        except (IndexError, KeyError) as e:
            hardware_ids = list(self.board_model.get_all_hardware_ids())
            try:
                idsmu2_modules = [module.get_hardware_id() for module in self.board_model.idSmu2Modules.as_list()]
            except Exception:
                idsmu2_modules = ["unknown"]
            msg = (
                f"idSMUx: Module '{self.board_id}' of port {self.channel_name} is not an idSMU2 module of its board. "
                f"Hardware ids on the board: {hardware_ids}. idSMU2 modules: {idsmu2_modules}."
            )
            raise ValueError(msg) from e
        self.channel_number = int(self.channel_name[-1])
        self.channel = self.smu.smu.channels[self.channel_number]
        self.channel.name = self.channel_name

    @staticmethod
    def _board_has_prefix(board_model: object, board_prefix: str) -> bool:
        """Check whether a board has hardware ids of the form '<board_prefix>.<slot>[.<channel>]'."""
        return any(hardware_id.split(".")[0] == board_prefix for hardware_id in board_model.get_all_hardware_ids())

    def _find_board(self, service: object, board_prefix: str) -> object:
        """Return the board of the service whose hardware ids start with the 'Mx' component of the port."""
        addresses = list(service.get_board_addresses())
        for address in addresses:
            board = service.get_board(address)
            if self._board_has_prefix(board, board_prefix):
                return board
        msg = f"idSMUx: No board '{board_prefix}' found for port {self.channel_name}. Detected boards: {addresses}"
        raise ValueError(msg)

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return hardware id, firmware version and channel name of the module this channel belongs to."""
        return (
            f"aSpectSystems idSMU2, hardware id {self.smu.get_hardware_id()}, "
            f"firmware {self.smu.get_firmware_version()}, channel {self.channel_name}"
        )

    @command(returns=("voltage_min", "voltage_max", "current_min", "current_max"), reads="state")
    def get_output_ranges(self) -> tuple[Volts, Volts, Amperes, Amperes]:
        """Return the output ranges of the channel as (min voltage, max voltage, min current, max current)."""
        v_min, v_max, i_min, i_max = self.channel.output_ranges
        return float(v_min), float(v_max), float(i_min), float(i_max)

    @command
    def set_voltage(self, voltage: Volts) -> None:
        """Force a voltage on the channel.

        The current compliance for the mode 'Voltage' must have been set before, with 'set_compliance' while this
        mode is active or with 'set_compliance(value, mode="Voltage")'. Without it, nothing is changed and an error is
        raised. A compliance of the other source mode is never reused. Changing between forcing voltage and current
        is rejected while the output is enabled. With the output disabled, the engine resets the
        clamps on the change, so the channel is first put into the new mode at 0 V and the compliance of this mode is
        applied before and after the value is set.

        Args:
            voltage: Voltage in V, within the output range of the channel.
        """
        voltage = float(voltage)
        v_min, v_max, _, _ = self.channel.output_ranges
        if not v_min <= voltage <= v_max:
            msg = f"Voltage {voltage} V out of range {v_min} V to {v_max} V"
            raise ValueError(msg)
        compliance = self._compliance_by_mode["Voltage"]
        if compliance is None:
            msg = "idSMUx: Set the current compliance for voltage mode first, with set_compliance (mode 'Voltage')."
            raise ValueError(msg)
        if self.source_mode != "Voltage":
            if self.channel.enabled:
                msg = (
                    "idSMUx: The source mode cannot be changed to 'Voltage' while the output is enabled. "
                    "Disable the output first."
                )
                raise RuntimeError(msg)
            self.channel.voltage = 0.0
            self.source_mode = "Voltage"
        self._apply_clamp(compliance)
        self.channel.voltage = voltage
        self._apply_clamp(compliance)

    @command
    def set_current(self, current: Amperes) -> None:
        """Force a current on the channel.

        The voltage compliance for the mode 'Current' must have been set before, with 'set_compliance' while this
        mode is active or with 'set_compliance(value, mode="Current")'. Without it, nothing is changed and an error is
        raised. A compliance of the other source mode is never reused. Changing between forcing voltage and current
        is rejected while the output is enabled. With the output disabled, the engine resets the
        clamps on the change, so the channel is first put into the new mode at 0 A and the compliance of this mode is
        applied before and after the value is set. With the range set to 'Auto' in the GUI, the range is not
        selected from the value here, set it with 'set_current_range'.

        Args:
            current: Current in A, within the output range of the channel.
        """
        current = float(current)
        _, _, i_min, i_max = self.channel.output_ranges
        if not i_min <= current <= i_max:
            msg = f"Current {current} A out of range {i_min} A to {i_max} A"
            raise ValueError(msg)
        compliance = self._compliance_by_mode["Current"]
        if compliance is None:
            msg = "idSMUx: Set the voltage compliance for current mode first, with set_compliance (mode 'Current')."
            raise ValueError(msg)
        if self.source_mode != "Current":
            if self.channel.enabled:
                msg = (
                    "idSMUx: The source mode cannot be changed to 'Current' while the output is enabled. "
                    "Disable the output first."
                )
                raise RuntimeError(msg)
            self.channel.current = 0.0
            self.source_mode = "Current"
        self._apply_clamp(compliance)
        self.channel.current = current
        self._apply_clamp(compliance)

    @command
    def set_current_range(self, range_name: SmuRangeName) -> None:
        """Set a fixed current range of the channel.

        Args:
            range_name: One of '5 µA - idSMU2', '20 µA - idSMU2', '200 µA - idSMU2', '2 mA - id SMU2' and
                '70 mA - idSMU2'. The ranges of the DPS module are not supported here.
        """
        self.channel.autorange = False
        self.board_model.set_current_ranges(self.current_ranges[range_name], [self.channel.name])

    @command
    def set_autorange(self, enabled: bool) -> None:
        """Switch the internal autoranging of the channel on or off.

        The internal autoranging switches the range only when the set value changes.

        Args:
            enabled: True to switch the internal autoranging on.
        """
        self.channel.autorange = bool(enabled)

    @command
    def set_speed(self, speed: Speed) -> None:
        """Set the measurement speed, i.e. the number of samples averaged per measurement.

        Args:
            speed: One of 'Very fast', 'Fast', 'Medium', 'Slow', 'Very slow'.
        """
        self.speed = speed
        self.channel.sample_count = self.speed_options[speed]

    @command
    def enable_output(self) -> None:
        """Switch the output of the channel on."""
        if not self.channel.enabled:
            self.channel.enabled = True

    @command
    def disable_output(self) -> None:
        """Switch the output of the channel off."""
        if self.channel.enabled:
            self.channel.enabled = False

    @command(composite=True)
    def set_output(self, output: bool) -> None:
        """Switch the output of the channel on or off, with 'enable_output' or 'disable_output'."""
        if output:
            self.enable_output()
        else:
            self.disable_output()

    @command(returns=("output",), reads="setpoint")
    def get_output_state(self) -> bool:
        """Return whether the output of the channel is switched on."""
        return bool(self.channel.enabled)

    @command(returns=("voltage", "current"))
    def get_voltage_and_current(self) -> tuple[Volts, Amperes]:
        """Measure voltage and current of the channel.

        Returns:
            Tuple of (voltage in V, current in A).
        """
        return float(self.channel.voltage), float(self.channel.current)

    @command(returns=("compliance",), reads="setpoint")
    def get_compliance(self) -> float:
        """Return the symmetric compliance (clamp) of the channel in V or A, depending on the source mode.

        Returns:
            The upper clamp value of the channel.
        """
        return float(self.channel.clamp_high_value)

    @command(returns=("current_range",), reads="setpoint")
    def get_current_range(self) -> str:
        """Return the name of the present current range of the channel, e.g. 'Range_2mA'."""
        return str(self.channel.current_range)

    @command(returns=("transient",))
    def measure_transient(
        self,
        points: Annotated[int, Range(1, 1000)],
        sample_count: SampleCount = 1,
        measure: Literal["current", "voltage"] = "current",
    ) -> dict:
        """Record a time-resolved series of measurements of the channel, e.g. the charging current of a capacitor.

        Start it right after the voltage step to be observed. The measurements are made back to back by the device,
        so the time stamps come from the device and not from the PC. Voltage and current are not measured
        simultaneously: call it once per quantity if both are needed.

        Args:
            points: Number of consecutive measurements, between 1 and 1000.
            sample_count: Number of samples averaged per measurement, a power of 2 between 1 and 65536.
            measure: 'current' or 'voltage'.

        Returns:
            Dictionary with 'time_us' (device time stamps in µs), 'values' (A or V) and 'measure'.
        """
        points = int(points)
        sample_count = int(sample_count)

        mode = MeasurementMode.isense if measure == "current" else MeasurementMode.vsense
        self.board_model.set_measurement_modes(mode, [self.channel.name])
        result = self.smu.measure_channels_async(
            sample_count=sample_count,
            repetitions=points,
            channel_numbers=[self.channel.name],
            wait_for_trigger=False,
        ).get()
        if not result.is_result():
            msg = f"idSMUx: transient measurement failed: {result.to_json()}"
            raise RuntimeError(msg)
        return {
            "measure": measure,
            "time_us": [float(t) for t in result.timecode],
            "values": [float(v) for v in result.get_float_values(self.channel.name)],
        }

    @command(returns=("list_sweep",))
    def list_sweep_linear(
        self,
        start: Volts,
        stop: Volts,
        points: Annotated[int, Range(2, MAX_LIST_POINTS)],
        delay_us: Microseconds = 1000,
        sample_count: SampleCount = 1,
    ) -> dict:
        """Run a fast voltage sweep on the device and measure the current at every point.

        The sweep runs inside the device without PC latency (at most 52 steps). All other enabled channels of the
        board hold their present voltage and are measured at every point as well, so a bias on another channel stays
        applied. Set the compliance and the current range of the channels beforehand.

        Args:
            start: First voltage in V.
            stop: Last voltage in V.
            points: Number of sweep steps, between 2 and 52. The sweep returns points + 1 values, start and stop
                included.
            delay_us: Settling time between setting a voltage and measuring, in µs.
            sample_count: Number of samples averaged per point, a power of 2.

        Returns:
            Dictionary with 'voltage' (forced values), 'current' (this channel, in A), 'time_us' (device time stamps)
            and 'others' (channel name -> list of currents in A of the other enabled channels).
        """
        points = int(points)
        v_min, v_max, _, _ = self.channel.output_ranges
        if not (v_min <= float(start) <= v_max and v_min <= float(stop) <= v_max):
            msg = f"Sweep {start} V to {stop} V out of range {v_min} V to {v_max} V"
            raise ValueError(msg)
        if self.source_mode != "Voltage" or self._compliance_by_mode["Voltage"] is None:
            msg = (
                "idSMUx: The sweep forces voltage. Set the current compliance for voltage mode and call 'set_voltage' "
                "first, so that the channel is in voltage mode with its own compliance."
            )
            raise RuntimeError(msg)
        if not self.channel.enabled:
            msg = "idSMUx: Switch the output on with 'enable_output' before the sweep."
            raise RuntimeError(msg)

        other_names = [ch.name for ch in self.smu.smu.channels.as_list() if ch.enabled and ch.name != self.channel.name]

        self.board_model.set_measurement_modes(MeasurementMode.isense, [self.channel.name, *other_names])

        config = ListSweepChannelConfiguration()
        config.set_linear_sweep(float(start), float(stop), points)
        sweep = ListSweep(self.smu.name, self.board_model)
        sweep.add_channel_configuration(self.channel.name, config)
        for name in other_names:
            hold = ListSweepChannelConfiguration()
            hold.set_constant_force_mode(points)
            sweep.add_channel_configuration(name, hold)
        sweep.set_measurement_delay(int(delay_us))
        sweep.set_sample_count(int(sample_count))
        if not sweep.can_run():
            msg = "idSMUx: The sweep is too large for the device memory, reduce the number of points."
            raise ValueError(msg)
        error = sweep.run()
        if error:
            msg = f"idSMUx: List sweep failed: {error}"
            raise RuntimeError(msg)

        return {
            "voltage": [float(v) for v in config.force_values],
            "current": [float(i) for i in sweep.get_measurement_result(self.channel.name)],
            "time_us": [float(t) for t in sweep.timecode],
            "others": {n: [float(i) for i in sweep.get_measurement_result(n)] for n in other_names},
        }
