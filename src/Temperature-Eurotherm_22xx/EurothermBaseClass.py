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
# * Module: Temperature
# * Instrument: Eurotherm controllers, base class shared by the Eurotherm drivers

from __future__ import annotations

from typing import Annotated, Any

import minimalmodbus
import serial
from pysweepme import debug
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Percent = Annotated[float, Unit("%")]
Celsius = Annotated[float, Unit("°C")]
CelsiusPerMinute = Annotated[float, Unit("°C/min")]

SWEEP_MODES = ("Temperature", "Output in %", "None")
TEMPERATURE_UNITS = ("°C", "K", "°F")

PORT_SYNTAX = (
    "Add the Modbus address to the COM port using the syntax 'COM1:{address}', e.g. 'COM1:3'. "
    "For the EI-Bisync protocol use 'COM1:EI{address}', e.g. 'COM1:EI3'."
)


class Eurotherm(EmptyDevice):
    """Base class of the Eurotherm drivers.

    Most registers are the same for all models; a model driver overrides the ones that differ.

    The controller and the module can use different ramp rate units. All conversions therefore go through seconds:
    a value of the user is converted to temperature unit per s and then to the unit of the instrument, and the other
    way round. self.rampunit_conversion_instr and self.rampunit_conversion_user are the factors between the unit of the
    instrument or the user and seconds.
    """

    def __init__(self) -> None:
        """Define the registers, the default port properties and the returned variables."""
        super().__init__()

        self.shortname = "Eurotherm"

        self.port_types = ["COM"]

        # EI-Bisync default: 1 Start / 7 Data / Even parity / 1 Stop Bit / 9600
        self.default_port_properties_EI_Bisync = {
            "timeout": 0.15,
            "baudrate": 9600,
            "parity": "E",  # Even is default for EI-Bisync
            "bytesize": 7,
            "stopbits": 1,
        }

        # Modbus default: 1 Start / 8 Data / No Parity / 1 Stop Bit / 9600
        self.default_port_properties_Modbus = {
            "timeout": 1,
            "baudrate": 9600,  # Default is 9600
            "parity": "N",  # None,Even,Odd -> Default is None
            "bytesize": 8,
            "stopbits": 1,
        }

        # Registers
        self.registers = {
            # "<Name>" : (<Modbus  register>, <has digits>, <EI-Bisync mnemonic>)
            "Baudrate": (12548, 0, "h4"),  # Modbus only
            "Parity": (12549, 0, "h5"),  # Modbus only
            "Resolution": (12550, 0, "h6"),  # Modbus only
            "DecimalPointPosition": (525, 0, "QD"),  # Modbus only needed, but can be called with EI-Bisync as well
            "LaFunc": (12355, 0, "k3"),
            "LbFunc": (12419, 0, "l3"),
            "ControlType": (512, 0, "Q0"),
            "ControlAction": (7, 0, "CA"),
            "PowerFeedbackEnable": (565, 0, "Pe"),
            "ManualAutoTransferPDcontrol": (555, 0, "QQ"),
            "Display": (106, 0, "WC"),
            "ProcessValue1": (1, 1, "PV"),
            "ProcessValue2": (1 + 4 * 256, 1, "PV"),
            "SetPoint1": (2, 1, "SL"),
            "SetPoint2": (2 + 4 * 256, 1, "SL"),
            "RemoteSetPoint1": (26, 1, "R1"),
            "RemoteSetPoint2": (26 + 4 * 256, 1, "R1"),  # should be used if Temperature is changed very often.
            "LocalRemoteSetpointSelect1": (256 + 20, 0, "rE"),  # must be activated to use RemoteSetPoint1
            "LocalRemoteSetpointSelect2": (256 + 20 + 4 * 256, 0, "rE"),
            "ManualOutput1": (3, 1, "OP"),
            "ManualOutput2": (3 + 4 * 256, 1, "OP"),
            "WorkingOutput1": (4, 1, "WO"),
            "WorkingOutput2": (4 + 4 * 256, 1, "WO"),
            "WorkingSetPoint1": (5, 1, "SP"),  # read-only
            "WorkingSetPoint2": (5 + 4 * 256, 1, "SP"),  # read-only
            "AutoTune1": (256 + 14, 0, "AT"),
            "AutoTune2": (256 + 14 + 4 * 256, 0, "AT"),
            "ManualMode1": (256 + 17, 0, "mA"),
            "ManualMode2": (256 + 17 + 4 * 256, 0, "mA"),
            "SetPointRampRate1": (35, 1, "RR"),
            "SetPointRampRate2": (35 + 4 * 256, 1, "RR"),
            "ValvePosition": (53, 0, "VP"),
            "Pb1": (6, 0, "XP"),
            "ti1": (8, 0, "TI"),
            "td1": (9, 0, "TD"),
            "Pb2": (6 + 4 * 256, 0, "XP"),
            "ti2": (8 + 4 * 256, 0, "TI"),
            "td2": (9 + 4 * 256, 0, "TD"),
            "CutBackLow1": (17, 0, "LB"),
            "CutBackHigh1": (18, 0, "HB"),
            "CutBackLow2": (17 + 4 * 256, 0, "LB"),
            "CutBackHigh2": (18 + 4 * 256, 0, "HB"),
            "OutputHigh1": (30, 1, "HO"),
            "OutputLow1": (31, 1, "LO"),
            "OutputHigh2": (30 + 4 * 256, 1, "HO"),
            "OutputLow2": (31 + 4 * 256, 1, "LO"),
            "SetpointHighLimit1": (111, 1, "HS"),
            "SetpointLowLimit1": (112, 1, "LS"),
            "SetpointHighLimit2": (111 + 4 * 256, 1, "HS"),
            "SetpointLowLimit2": (112 + 4 * 256, 1, "LS"),
            "Addr": (131, 0, "Ad"),
            "RampUnit": (8192 + 2, 0, "d0"),  # Program General Data register, maybe only 2400 series
        }

        self.channels_available = ["1"]

        self.STX = chr(0x02)  # STX Start of data in a message
        self.ETX = chr(0x03)  # ETX End of message
        self.EOT = chr(0x04)  # EOT End of transmission sequence
        self.ENQ = chr(0x05)  # ENQ Enquiry for a value
        self.ACK = chr(0x06)  # ACK Positive Acknowledge
        self.NAK = chr(0x15)  # NAK Negative Acknowledge

        self._digits = 0

        # GUI parameters and the values configure() converts from them
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = ""
        self.channel: str = "1"
        self.sweepmode: str = "Temperature"
        self.temperature_unit: str = "°C"
        self.rate: str = ""
        self.output_max: str = ""
        self.idle_temperature: str | None = None
        self.idle_temperature_celsius: float | None = None
        self.zeroOutputaftersweep: bool = True  # name kept from earlier versions

        # Connection
        self.com_port: str = ""
        self.address: str = ""
        self.comm_type: str | None = None
        self.retries: int = 0
        self.GID: str = ""
        self.UID: str = ""
        self.CHAN: str = ""

        self.output_high: float = 100.0
        self.output_low: float = 0.0
        self.rampunit_conversion_user: float = 60.0  # conversion from min to s
        self.rampunit_conversion_instr: float = 60.0

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI parameters with their defaults."""
        return {
            "SweepMode": list(SWEEP_MODES),
            "Channel": self.channels_available,
            "TemperatureUnit": list(TEMPERATURE_UNITS),
            "ZeroPowerAfterSweep": True,
            "Rate": "",  # empty means 'as is'
            "OutputMax": "",  # empty means 'as is'
            "IdleTemperature": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI parameters; configure() converts and validates them."""
        self.gui_parameters = parameters

        self.port_string = parameters.get("Port", "")
        self.channel = parameters.get("Channel", self.channels_available[0])
        self.sweepmode = parameters.get("SweepMode", "Temperature")
        self.temperature_unit = parameters.get("TemperatureUnit", "°C")
        self.rate = parameters.get("Rate", "")  # empty: the ramp rate is not changed during 'configure'
        self.output_max = parameters.get("OutputMax", "")  # empty: OutputHigh is not changed during 'configure'
        self.idle_temperature = parameters.get("IdleTemperature")  # None or empty: no idle temperature
        self.zeroOutputaftersweep = parameters.get("ZeroPowerAfterSweep", True)

        self.variables = ["Temperature", "Output"]
        self.units = [self.temperature_unit, "%"]
        self.plottype = [True, True]
        self.savetype = [True, True]

    def connect(self) -> None:  # noqa: C901, PLR0912, PLR0915 - one branch per protocol
        """Open the COM port with the EI-Bisync protocol or Modbus, depending on the address in the port."""
        self.comm_type = None

        # The port is given as 'COM1:3' for Modbus or 'COM1:EI3' for EI-Bisync
        if ":" in self.port_string:
            self.com_port, self.address = self.port_string.split(":")
        else:
            self.com_port, self.address = self.port_string, ""

        if not self.com_port.startswith("COM"):
            msg = f"Select a valid COM port, not '{self.port_string}'. {PORT_SYNTAX}"
            raise ValueError(msg)

        if self.address == "":
            raise ValueError(PORT_SYNTAX)

        if self.address.startswith("EI"):  # EI-Bisync
            if not self.address[2:].isdigit():
                msg = f"The EI-Bisync address '{self.address}' is not a number. {PORT_SYNTAX}"
                raise ValueError(msg)

            self.retries = 0
            address = f"{int(self.address[2:]):02d}"
            self.GID = address[0]
            self.UID = address[1]
            self.CHAN = self.channel if len(self.channels_available) > 1 else ""
            self.comm_type = "EI-Bisync"

            self.port = serial.Serial()
            self.port.port = self.com_port
            # serial.rs485.RS485 instead of serial.Serial may be needed to change the write method for RS-485

            if self.port.isOpen():
                self.port.close()

            self.port.open()

            for key in self.default_port_properties_EI_Bisync:
                if key not in self.port_properties:
                    self.port_properties[key] = self.default_port_properties_EI_Bisync[key]

            self.port.timeout = self.port_properties["timeout"]
            self.port.baudrate = self.port_properties["baudrate"]
            self.port.parity = self.port_properties["parity"]
            self.port.bytesize = self.port_properties["bytesize"]
            self.port.stopbits = self.port_properties["stopbits"]

            # Once added for testing, might help if an RS-485 adapter does not work: set self.port.rs485_mode to
            # serial.rs485.RS485Settings with rts_level_for_tx True, rts_level_for_rx False and loopback False.

            self.port.reset_input_buffer()
            self.port.reset_output_buffer()

        else:  # Modbus
            if not self.address.isdigit():
                msg = f"The Modbus address '{self.address}' is not a number. {PORT_SYNTAX}"
                raise ValueError(msg)

            self.port = minimalmodbus.Instrument(
                self.com_port,
                int(self.address),
                close_port_after_each_call=False,
                debug=False,
            )
            self.comm_type = "Modbus"

            for key in self.default_port_properties_Modbus:
                if key not in self.port_properties:
                    self.port_properties[key] = self.default_port_properties_Modbus[key]

            # self.port.serial is the underlying pyserial COM port object of minimalmodbus
            self.port.serial.timeout = self.port_properties["timeout"]
            self.port.serial.baudrate = self.port_properties["baudrate"]
            self.port.serial.parity = self.port_properties["parity"]
            self.port.serial.bytesize = self.port_properties["bytesize"]
            self.port.serial.stopbits = self.port_properties["stopbits"]

        # first communication must be always retrieving the resolution for Modbus
        if self.comm_type == "Modbus":
            self._digits = self._get_decimal_positions()

        self.output_high = self.get_output_high()
        self.output_low = self.get_output_low()

    def disconnect(self) -> None:
        """Close the COM port."""
        if self.comm_type == "Modbus":
            self.port.serial.close()  # here we close the serial port created by minimalmodbus
        elif self.comm_type == "EI-Bisync":
            self.port.close()

    def initialize(self) -> None:
        """Read the ramp rate unit of the instrument."""
        self.rampunit_conversion_instr = self._get_rampunit_conversion_to_s()

    def configure(self) -> None:
        """Validate the GUI parameters and set the mode, the ramp rate and the maximum output."""
        if self.sweepmode not in SWEEP_MODES:
            msg = f"Sweep mode '{self.sweepmode}' is not supported. Use one of {list(SWEEP_MODES)}."
            raise ValueError(msg)
        if self.temperature_unit not in TEMPERATURE_UNITS:
            msg = f"Temperature unit '{self.temperature_unit}' is not supported. Use one of {list(TEMPERATURE_UNITS)}."
            raise ValueError(msg)
        if str(self.channel) not in self.channels_available:
            msg = f"Channel '{self.channel}' is not available. Use one of {self.channels_available}."
            raise ValueError(msg)

        rate_value = None if self.rate == "" else self._to_float("Rate", self.rate)
        output_max = None if self.output_max == "" else self._to_float("OutputMax", self.output_max)

        self.idle_temperature_celsius = None
        if self.idle_temperature not in ("", None):
            self.idle_temperature_celsius = self._to_celsius(self._to_float("IdleTemperature", self.idle_temperature))

        if self.sweepmode == "Temperature":
            self.set_automatic(True)

            if rate_value is not None:
                if self.temperature_unit == "°F":
                    rate_value = 5 / 9 * (rate_value - 32.0)

                self.set_setpoint_ramprate(rate_value)

        elif self.sweepmode == "Output in %":
            self.set_manual(True)

        if output_max is not None:
            self.set_output_high(output_max)

    def unconfigure(self) -> None:
        """Set the output to zero if selected and go to the idle temperature, if one is given."""
        if self.zeroOutputaftersweep:
            self.set_manual(True)
            self.set_output_low(0.0)
            self.set_output(self._clip_output(0.0))

        if self.idle_temperature_celsius is not None:
            self.set_setpoint_temperature(self.idle_temperature_celsius)

    def apply(self) -> None:
        """Set the temperature setpoint or the output, depending on the sweep mode."""
        if self.sweepmode == "Temperature":
            self.set_setpoint_temperature(self._to_celsius(float(self.value)))

        elif self.sweepmode == "Output in %":
            self.set_output(self._clip_output(float(self.value)))

    def call(self) -> list[float]:
        """Return the process temperature in the selected unit and the output in %."""
        temp_real = self.get_process_temperature()
        output = self.get_output()

        return [temp_real, output]

    # check_driver: ignore DC004 - a hook of the Temperature module
    def measure_temperature(self) -> float:
        """Return the process temperature in the selected unit; called by the Temperature module."""
        return self.get_process_temperature()

    # --- Communication commands ---
    # The commands act on the channel selected in the GUI and need 'connect'.

    @command
    def set_manual(self, manual: bool) -> None:
        """Switch to manual mode (True), in which the output is set directly, or to automatic mode (False)."""
        if manual == (int(self._read_register("ManualMode")) == 1):
            return  # Nothing to do because the mode is already correct

        self._write_register("ManualMode", 1 if manual else 0)

    @command(returns=("manual",), reads="setpoint")
    def get_manual(self) -> bool:
        """Return True in manual mode and False in automatic mode."""
        return int(self._read_register("ManualMode")) == 1

    @command(composite=True)
    def set_automatic(self, automatic: bool) -> None:
        """Switch to automatic mode (True), in which the controller follows the setpoint, or to manual mode (False)."""
        self.set_manual(not automatic)

    @command
    def set_display(self, display: int) -> None:
        """Select what the display shows: 0 standard, 1 load current, 2 output power, 3 program state, 5 blank, 6 valve.

        The codes are those of the 2400 series; other models may use others.
        """
        self._write_register("Display", display)

    @command(returns=("output",))
    def get_output(self) -> Percent:
        """Return the output power in %."""
        return self._read_register("ManualOutput")

    @command
    def set_output(self, output: Percent) -> None:
        """Set the output power in % in manual mode. It must lie between OutputLow and OutputHigh."""
        if not self.output_low <= output <= self.output_high:
            msg = f"Output {output} % is outside OutputLow {self.output_low} % to OutputHigh {self.output_high} %."
            raise ValueError(msg)

        self._write_register("ManualOutput", output)  # Modbus maybe needs to be signed

    @command(returns=("output_high",), reads="setpoint")
    def get_output_high(self) -> Percent:
        """Return the upper limit of the output power in %."""
        return self._read_register("OutputHigh")

    @command
    def set_output_high(self, output_high: Annotated[Percent, Range(None, 100.0)]) -> None:
        """Set the upper limit of the output power in %. It must be above OutputLow and at most 100 %."""
        if output_high <= self.output_low:
            msg = f"OutputHigh {output_high} % must be above OutputLow {self.output_low} %. Change OutputLow first."
            raise ValueError(msg)

        self._write_register("OutputHigh", output_high)
        self.output_high = output_high

    @command(returns=("output_low",), reads="setpoint")
    def get_output_low(self) -> Percent:
        """Return the lower limit of the output power in %."""
        return self._read_register("OutputLow")

    @command
    def set_output_low(self, output_low: Annotated[Percent, Range(0.0, None)]) -> None:
        """Set the lower limit of the output power in %. It must be at least 0 % and below OutputHigh."""
        if output_low >= self.output_high:
            msg = f"OutputLow {output_low} % must be below OutputHigh {self.output_high} %. Change OutputHigh first."
            raise ValueError(msg)

        self._write_register("OutputLow", output_low)
        self.output_low = output_low

    @command(returns=("temperature",))
    def get_process_temperature(self) -> float:
        """Return the process temperature in the temperature unit selected in the GUI."""
        res = self._read_register("ProcessValue")

        if self.temperature_unit == "K":
            res = res + 273.15
        elif self.temperature_unit == "°F":
            res = (9.0 / 5 * res) + 32.0

        return res

    @command(returns=("setpoint_temperature",), reads="setpoint")
    def get_setpoint_temperature(self) -> Celsius:
        """Return the temperature setpoint in °C."""
        return self._read_register("SetPoint")

    @command
    def set_setpoint_temperature(self, setpoint_temperature: Celsius) -> None:
        """Set the temperature setpoint in °C."""
        self._write_register("SetPoint", setpoint_temperature)

    @command(returns=("setpoint_ramprate",), reads="setpoint")
    def get_setpoint_ramprate(self) -> CelsiusPerMinute:
        """Return the ramp rate of the setpoint in °C per minute."""
        value = self._read_register("SetPointRampRate")
        return float(value) / self.rampunit_conversion_instr * self.rampunit_conversion_user

    @command
    def set_setpoint_ramprate(self, setpoint_ramprate: CelsiusPerMinute) -> None:
        """Set the ramp rate of the setpoint in °C per minute."""
        value = float(setpoint_ramprate) * self.rampunit_conversion_instr / self.rampunit_conversion_user
        self._write_register("SetPointRampRate", value)

    @command(returns=("rampunit",), reads="state")
    def get_rampunit(self) -> int:
        """Return the unit of the ramp rate of the instrument: 0 per second, 1 per minute, 2 per hour."""
        return int(self._read_register("RampUnit"))

    @command(returns=("resolution",), reads="setpoint")
    def get_resolution(self) -> int:
        """Return the resolution of the readings: 0 full, 1 integer (350x: the number of decimal places)."""
        return int(self._read_register("Resolution"))

    @command
    def set_resolution(self, resolution: int) -> None:
        """Set the resolution of the readings: 0 full, 1 integer (350x: the number of decimal places)."""
        self._write_register("Resolution", resolution)

    @command(returns=("decimalpoint_positions",), reads="state")
    def get_decimalpoint_positions(self) -> int:
        """Return the number of decimal places: 0 nnnn., 1 nnn.n, 2 nn.nn."""
        return int(self._read_register("DecimalPointPosition"))

    # --- Helpers ---

    def _to_float(self, key: str, text: str) -> float:
        """Convert a GUI value to float, or raise a message naming the field."""
        try:
            return float(text)
        except ValueError:
            msg = f"{key} must be a number or empty, not '{text}'."
            raise ValueError(msg) from None

    def _to_celsius(self, temperature: float) -> float:
        """Convert a temperature in the selected unit to °C, the unit of the instrument."""
        if self.temperature_unit == "K":
            return temperature - 273.15
        if self.temperature_unit == "°F":
            return 5 / 9 * (temperature - 32.0)
        return temperature

    def _clip_output(self, output: float) -> float:
        """Limit a sweep value of the output to OutputLow and OutputHigh, as the driver always did, with a note."""
        if output < self.output_low:
            debug(f"Output value ({output:1.1f}%) below Output low ({self.output_low:1.1f}%)")
            return self.output_low
        if output > self.output_high:
            debug(f"Output value ({output:1.1f}%) above Output high ({self.output_high:1.1f}%)")
            return self.output_high
        return output

    def _get_rampunit_conversion_to_s(self) -> float:
        """Return the factor from the ramp rate unit of the instrument to seconds.

        The default is 60.0 as the standard unit is min. A driver for a model with a variable ramp rate unit
        overrides this function to return a value that depends on the unit.
        """
        return 60.0

    def _get_decimal_positions(self) -> int:
        """Return the number of decimal positions of the readings."""
        resolution = self.get_resolution()

        if resolution == 0:  # Full resolution is selected and we have to ask for the number of decimal point positions
            decimal_point_positions = self.get_decimalpoint_positions()
        elif resolution == 1:  # Integer resolution
            decimal_point_positions = 0
        else:
            msg = f"Unknown resolution {resolution} returned by the instrument."
            raise ValueError(msg)

        return decimal_point_positions

    def _print_all_registers(self) -> None:
        """Read all known registers and the first 200 registers and write them to the debug log."""
        for key in self.registers:
            debug(f"{key} {self._read_register(key)}")

        for i in range(200):
            debug(f"{i + 1} {self.port.read_register(i + 1, 0)}")

    def _get_digits(self, key: str) -> int:  # noqa: ARG002 - a model driver can use the key
        """Return the number of decimal places of a register; a model driver can override it."""
        return self._digits

    def _write_register(self, key: str, value: float) -> None:
        """Write a value to a register, with Modbus or EI-Bisync."""
        if key not in self.registers:
            key = key + str(self.channel)  # we add the channel only if the parameter is not a general parameter

        digits = self.registers[key][1]

        if self.comm_type == "Modbus":
            address = self.registers[key][0]

            if digits > 0:
                digits = self._get_digits(key)
                value = round(float(value), digits)
            else:
                value = int(float(value))

            try:
                self.port.write_register(address, value, digits)
            except (minimalmodbus.ModbusException, OSError, ValueError, TypeError) as e:
                # the run goes on as before, the failed write is reported in the debug log
                debug(f"Eurotherm: cannot write value '{value}' to register '{key}': {e!r}")

        elif self.comm_type == "EI-Bisync":
            self.retries += 1

            if self.port.in_waiting > 0:
                self.port.read(self.port.in_waiting)  # discard what is left from an earlier message

            c1, c2 = self.registers[key][2]

            # [EOT](GID)(GID)(UID)(UID)[STX](CHAN)(C1)(C2)<DATA>[ETX](BCC)  # noqa: ERA001 - message format
            data = str(round(value, digits))
            msg = (
                self.EOT + self.GID + self.GID + self.UID + self.UID + self.STX + self.CHAN + c1 + c2 + data + self.ETX
            )

            # calculate checksum
            bcc = self._calculate_checksum(self.CHAN + c1 + c2 + data + self.ETX)
            msg += bcc

            self.port.write(msg.encode())

            answer = self.port.read(1).decode("latin-1")

            # this might be needed for RS485 adapters with FTDI chip that receive a \x00 after each message
            if answer == chr(0x00):
                answer = self.port.read(1).decode("latin-1")

            # the answer is ACK or NAK
            if answer == self.ACK:
                self.retries = 0
                return

            debug(f"Eurotherm was not able to set data '{data}' for register '{key}' during write")

            if self.retries < 30:  # noqa: PLR2004 - number of retries
                self._write_register(key, value)
                return

            msg = f"Eurotherm was not able to set data '{data}' for register '{key}' after 30 retries."
            raise RuntimeError(msg)

    def _read_register(self, key: str) -> float:  # noqa: C901, PLR0912, PLR0915 - one branch per protocol step
        """Read the value of a register, with Modbus or EI-Bisync."""
        if key not in self.registers:
            key = key + str(self.channel)  # we add the channel only if the parameter is not a general parameter

        if self.comm_type == "Modbus":
            try:
                address = self.registers[key][0]
                digits = self.registers[key][1]

                if digits > 0:
                    digits = self._get_digits(key)

                # minimalmodbus: read_register(registeraddress, number_of_decimals, functioncode=3, signed)
                res = self.port.read_register(address, digits, signed=True)

            except minimalmodbus.NoResponseError:
                msg = f"Cannot read value from register '{key}' because the instrument does not respond."
                raise ConnectionError(msg) from None

            return res

        if self.comm_type == "EI-Bisync":
            self.retries += 1

            if self.port.in_waiting > 0:
                self.port.read(self.port.in_waiting)  # discard what is left from an earlier message

            c1, c2 = self.registers[key][2]

            # [EOT](GID)(GID)(UID)(UID)(CHAN)(C1)(C2)[ENQ]  # noqa: ERA001 - message format
            msg = self.EOT + self.GID + self.GID + self.UID + self.UID + self.CHAN + c1 + c2 + self.ENQ

            self.port.write(msg.encode())

            # [STX](CHAN)(C1)(C2)<DATA>[ETX](BCC)  # noqa: ERA001 - message format
            answer = self.port.read(1).decode("latin-1")

            # this might be needed for RS485 adapters with FTDI chip that receive a \x00 after each message
            if answer == chr(0x00):
                answer = self.port.read(1).decode("latin-1")

            if answer != self.STX:
                debug(
                    f"Eurotherm EI-Bisync communication: first character was '{answer}', "
                    f"but expected is STX character (0x02)",
                )

                if self.retries < 30:  # noqa: PLR2004 - number of retries
                    return self._read_register(key)
                msg = f"Unable to read value for register '{key}' after 30 retries."
                raise RuntimeError(msg)

            chan = ""
            if len(self.channels_available) > 1:
                chan = self.port.read(1).decode("latin-1")
            c1 = self.port.read(1).decode("latin-1")
            c2 = self.port.read(1).decode("latin-1")

            data = ""
            i = 0
            while True:
                i += 1

                answer = self.port.read(1).decode("latin-1")

                if answer == self.ETX:
                    break
                data += answer

                if i > 30:  # noqa: PLR2004 - maximum length of a message
                    if self.retries < 30:  # noqa: PLR2004 - number of retries
                        return self._read_register(key)
                    msg = f"Unable to read value for register '{key}' after 30 retries."
                    raise RuntimeError(msg)

            bcc = self.port.read(1).decode("latin-1")

            # calculate checksum
            bcc_calc = self._calculate_checksum(chan + c1 + c2 + data + self.ETX)

            # Let's readout trailing \x00 characters that might be detected by RS485 adapter with FTDI chip
            if self.port.in_waiting > 0:
                self.port.read(self.port.in_waiting)

            if bcc != bcc_calc:
                debug(f"Checksum failed for Eurotherm message '{msg}'")

                if self.retries < 30:  # noqa: PLR2004 - number of retries
                    return self._read_register(key)
                msg = f"Unable to read value for register '{key}' after 30 retries."
                raise RuntimeError(msg)

            self.retries = 0
            return float(data)

        msg = "The Eurotherm is not connected."
        raise ConnectionError(msg)

    def _calculate_checksum(self, message: str) -> str:
        """Return the EI-Bisync block check character: the XOR of all characters."""
        checksum = ord(message[0])

        for x in message[1:]:
            checksum ^= ord(x)

        return chr(checksum)
