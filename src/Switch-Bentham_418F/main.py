# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.

# MIT License

# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)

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
#
# SweepMe! driver
# * Module: Switch
# * Instrument: Bentham 418F optical chopper

from __future__ import annotations

import ctypes
import sys
import time
from enum import Enum
from pathlib import Path
from typing import Annotated, Any

from pysweepme.commands import CommandError, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

Hertz = Annotated[float, Unit("Hz")]

#: Seconds initialize() waits for the chopper to report remote operation (state 2).
REACH_TIMEOUT = 300

#: Chopper state "on (remote)" that initialize() waits for.
STATE_ON_REMOTE = 2

#: Size of the buffers the Bentham SDK writes text into (error report and version, at most 256 characters).
TEXT_BUFFER_SIZE = 256


class Device(EmptyDevice):
    """Driver for the Bentham 418F optical chopper, controlled through the Bentham SDK DLL."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Chopper 418F"

        self.variables = ["Frequency"]
        self.units = ["Hz"]
        self.plottype = [True]
        self.savetype = [True]

        self.sweep_mode: str = "Frequency in Hz"
        self.dll: Any = None

    def find_ports(self) -> list[str]:
        """Return a placeholder port, as the SDK finds the chopper by itself."""
        # The option "Automatic detection" tells the user that no port must be selected, as people might wonder why
        # the port field is otherwise empty.
        return ["Automatic detection"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": ["Frequency in Hz"],
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        self.sweep_mode = parameters.get("SweepMode", "Frequency in Hz")

    def connect(self) -> None:
        """Load the Bentham SDK and build the system model unless the chopper is already initialised."""
        driver_directory = Path(__file__).absolute().parent
        libs_directory = driver_directory / "libs"

        if sys.maxsize > 2**32:
            self.dll = self._load_dll(libs_directory / "benhw64.dll")
        else:
            # The 32-bit SDK needs the IEEE DLL loaded first.
            self.dll = self._load_dll(libs_directory / "IEEE_32M.dll")
            self.dll = self._load_dll(libs_directory / "benhw32_stdcall.dll")

        config_file = str(driver_directory / "Configuration files" / "system.cfg")
        attr_file = str(driver_directory / "Configuration files" / "system.atr")

        # The chopper can already communicate if the DLL was initialised before, e.g. in an earlier run.
        is_configured = self.get_frequency()

        # If the chopper is not configured yet, build the system model, load the setup and initialise.
        if is_configured < 0:
            self.build_system_model(config_file)
            self.load_setup(attr_file)
            self.initialise_hardware()

    def initialize(self) -> None:
        """Wait until the chopper runs in remote mode."""
        self.reach()

    def apply(self) -> None:
        """Set the new chopper frequency."""
        if self.sweep_mode == "Frequency in Hz":
            self.set_frequency(float(self.value))

    def reach(self) -> None:
        """Wait until the chopper reports remote operation (state 2), at most REACH_TIMEOUT seconds."""
        starttime = time.time()
        while True:
            if self.is_run_stopped():
                break
            state = self.get_state()

            if time.time() - starttime > REACH_TIMEOUT:
                msg = f"Timeout of {REACH_TIMEOUT} s reached while waiting for the chopper frequency."
                raise TimeoutError(msg)

            if state == STATE_ON_REMOTE:
                break

            time.sleep(1)

    def call(self) -> float:
        """Return the frequency read from the chopper."""
        return self.get_frequency()

    # --- Communication commands ---------------------------------------------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the version information of the Bentham SDK DLL."""
        self._check_dll()
        buffer = ctypes.create_string_buffer(TEXT_BUFFER_SIZE)
        self.dll.BI_version(buffer)
        return buffer.value.decode("ascii", errors="replace")

    @command(kind="run")
    def build_system_model(self, configuration_file: str) -> None:
        """Build the SDK system model from a system configuration file (system.cfg)."""
        self._check_dll()
        error_report = ctypes.create_string_buffer(TEXT_BUFFER_SIZE)
        status = self.dll.BI_build_system_model(self.cpointer(configuration_file), error_report)
        if status != 0:
            report = error_report.value.decode("ascii", errors="replace").strip()
            msg = f"Unable to build the system model of the Bentham SDK from '{configuration_file}'."
            if report:
                msg += f" SDK report: {report}"
            raise CommandError(msg, code=status)

    @command(kind="run")
    def load_setup(self, attribute_file: str) -> None:
        """Load the setup of the SDK system model from a system attribute file (system.atr)."""
        self._check_dll()
        status = self.dll.BI_load_setup(self.cpointer(attribute_file))
        if status != 0:
            msg = f"Unable to load the setup of the Bentham SDK from '{attribute_file}'."
            raise CommandError(msg, code=status)

    @command
    def initialise_hardware(self) -> None:
        """Initialise the hardware of the SDK system model (BI_initialise)."""
        self._check_dll()
        status = self.dll.BI_initialise()
        if status != 0:
            msg = "Unable to initialise the Bentham hardware."
            raise CommandError(msg, code=status)

    @command
    def set_frequency(self, frequency: Hertz) -> None:
        """Set the chopper frequency. An SDK error is only logged, as in earlier versions of the driver."""
        self.set_val("chopper", Token.ChopperFrequency, 1, ctypes.c_double(frequency))

    @command(returns=("frequency",))
    def get_frequency(self) -> Hertz:
        """Read the chopper frequency; -1 if the SDK reports an error."""
        return float(self.get_val("chopper", Token.ChopperFrequency, 1))

    @command(returns=("chopper_state",), reads="state")
    def get_state(self) -> float:
        """Read the chopper state: 0 off, 1 on (local), 2 on (remote), 3 off (remote); -1 on an SDK error."""
        return float(self.get_val("chopper", Token.ChopperState, 1))

    # --- Helpers ------------------------------------------------------------------------------------------------

    @staticmethod
    def _load_dll(path: Path) -> ctypes.WinDLL:
        """Load a DLL of the Bentham SDK, raising a ConnectionError that names the file if it cannot be loaded."""
        try:
            return ctypes.WinDLL(str(path))
        except (OSError, AttributeError) as exc:
            msg = (
                f"Unable to load the Bentham SDK library '{path}': {exc}. The DLLs ship in the libs folder of the "
                f"driver and need Windows and a Python of matching bitness."
            )
            raise ConnectionError(msg) from exc

    def _check_dll(self) -> None:
        """Raise if the Bentham SDK has not been loaded by connect()."""
        if self.dll is None:
            msg = "The Bentham SDK is not loaded. Connect the driver first."
            raise ConnectionError(msg)

    @staticmethod
    def cpointer(str_: str) -> ctypes.c_char_p:
        """Encode a text as the C string pointer the Bentham SDK expects."""
        byt = str_.encode("ascii")
        return ctypes.c_char_p(byt)

    # check_driver: ignore DC004 - a generic helper of the commands, not a command itself
    def get_val(self, hardware_id: str = "chopper", command: Token | None = None, ind: int = 0) -> float:
        """Read a component attribute with the DLL function BI_get.

        Args:
            hardware_id: Component identifier as set in the system configuration file.
            command: Token of the attribute.
            ind: Attribute index, used where an attribute token refers to one of several values.

        Returns:
            The attribute value, or -1 if the SDK reports an error.
        """
        self._check_dll()
        val = ctypes.c_double(0)  # the DLL writes the value into this variable
        success = self.dll.BI_get(self.cpointer(hardware_id), command.value, ind, ctypes.byref(val))

        # Kept from earlier versions: any value whose text contains "-1" counts as an error, too.
        if (success < 0) or (str(val).find("-1") >= 0):
            return -1

        return val.value

    # check_driver: ignore DC004 - a generic helper of the commands, not a command itself
    def set_val(
        self,
        hardware_id: str = "chopper",
        command: Token | None = None,
        ind: int = 0,
        value: ctypes.c_double | None = None,
    ) -> bool | int:
        """Set a component attribute with the DLL function BI_set.

        Args:
            hardware_id: Component identifier as set in the system configuration file.
            command: Token of the attribute.
            ind: Attribute index.
            value: The new value as ctypes object, e.g. ctypes.c_double.

        Returns:
            True on success, -1 if the SDK reports an error.
        """
        self._check_dll()
        success = self.dll.BI_set(self.cpointer(hardware_id), command.value, ind, value)

        if success < 0:
            debug(f"Bentham SDK error for command {command}: {value} {success}")
            return -1

        return True


class Token(Enum):
    """Attribute tokens of the Bentham SDK."""

    # -----------------------------------------------------------------------------

    # DLL Tokens below are taken from DLLTOKEN.txt that is shipped with this driver
    # Please have at the top of this file regarding the license and copyright information.

    # -----------------------------------------------------------------------------
    # Monochromator attributes
    # -----------------------------------------------------------------------------
    MonochromatorScanDirection = 10
    MonochromatorCurrentWL = 11
    MonochromatorCurrentDialReading = 12
    MonochromatorParkDialReading = 13
    MonochromatorCurrentGrating = 14
    MonochromatorPark = 15
    MonochromatorSelfPark = 16
    MonochromatorModeSwitchNum = 17
    MonochromatorModeSwitchState = 18
    MonochromatorCanModeSwitch = 19

    Gratingd = 20
    GratingZ = 21
    GratingA = 22
    GratingWLMin = 23
    GratingWLMax = 24
    GratingX2 = 25
    GratingX1 = 26
    GratingX = 27

    ChangerZ = 50

    # -----------------------------------------------------------------------------
    # Filter wheel attributes
    # -----------------------------------------------------------------------------
    FWheelFilter = 100
    FWheelPositions = 101
    FWheelCurrentPosition = 102

    # -----------------------------------------------------------------------------
    # TLS attributes
    # -----------------------------------------------------------------------------
    TLSCurrentPosition = 150
    TLSWL = 151
    TLSPOS = 152
    TLSSelectWavelength = 153
    TLSPositionsCommand = 154

    # -----------------------------------------------------------------------------
    # Switch-over box attributes
    # -----------------------------------------------------------------------------
    SOBInitialState = 200
    SOBState = 202

    # -----------------------------------------------------------------------------
    # SAM attributes
    # -----------------------------------------------------------------------------
    SAMInitialState = 300
    SAMSwitchWL = 301
    SAMState = 302
    SAMCurrentState = 303
    SAMDeflectName = 304
    SAMNoDeflectName = 305

    # -----------------------------------------------------------------------------
    # Stepper SAM attributes
    # -----------------------------------------------------------------------------
    SSEnergisedSteps = 320
    SSRelaxedSteps = 321
    SSMaxSteps = 322
    SSSpeed = 323
    SSMoveCurrent = 324
    SSIdleCurrent = 325

    # -----------------------------------------------------------------------------
    # 262
    # -----------------------------------------------------------------------------
    biRelay = 350  # noqa: N815 - spelling of the SDK token list
    biCurrentRelay = 351  # noqa: N815 - spelling of the SDK token list

    # -----------------------------------------------------------------------------
    # MVSS attributes
    # -----------------------------------------------------------------------------
    MVSSSwitchWL = 401
    MVSSWidth = 402
    MVSSCurrentWidth = 403
    MVSSSetWidth = 404
    MVSSConstantBandwidth = 405
    MVSSConstantwidth = 406
    MVSSSlitMode = 407
    MVSSPosition = 408

    # -----------------------------------------------------------------------------
    # ADC attributes
    # -----------------------------------------------------------------------------
    ADCSamplesPerReading = 500
    ADCAdaptiveIntegration = 501
    ADCSamplePeriod = 502
    ADCVolts = 504
    ADCAuxVolts = 507
    ADCAuxOffset = 508
    ADCAuxInput = 509

    # -----------------------------------------------------------------------------
    # SR810 ADC attributes
    # -----------------------------------------------------------------------------
    ADCTimeConstant = 505
    ADCXYThetaReading = 506

    # -----------------------------------------------------------------------------
    # ADC CHOPPER attributes
    # -----------------------------------------------------------------------------
    ADCChoppedAverages = 503

    # -----------------------------------------------------------------------------
    # General amplifier attributes
    # -----------------------------------------------------------------------------
    AmpGain = 600
    AmpChannel = 601
    AmpMinRange = 602
    AmpMaxRange = 603
    AmpStartRange = 604
    AmpUseSetup = 605
    AmpCurrentRange = 606
    AmpCurrentChannel = 607
    AmpOverload = 608
    AmpOverrideWl = 609
    AmpCurrentSetup = 610

    # -----------------------------------------------------------------------------
    # 225 attributes
    # -----------------------------------------------------------------------------
    A225TargetRange = 700
    A225PhaseVariable = 701
    A225PhaseQuadrant = 702
    A225TimeConstant = 703
    A225fMode = 704

    # -----------------------------------------------------------------------------
    # Camera attributes
    # -----------------------------------------------------------------------------
    CameraIntegrationTime = 800
    CameraWidthInPixels = 801
    CameraWidthInMM = 802
    CameraSAMState = 803
    CameraAutoRange = 804
    CameraMVSSWidth = 805
    CameraAverages = 806
    CameraMinITime = 807
    CameraMaxITime = 808
    CameraUnitMaxITime = 809
    CameraDataLToR = 810
    CameraBeta = 811
    CameraPhi = 812

    # -----------------------------------------------------------------------------
    # Motorised Stage attributes
    # -----------------------------------------------------------------------------
    MotorPosition = 900
    MotorStop = 901

    # -----------------------------------------------------------------------------
    # EBox Monitor attributes
    # -----------------------------------------------------------------------------
    EboxReadHv = 910
    EboxReadTemp = 911
    EboxReadHvRaw = 912
    EboxReadTempRaw = 913
    EboxWait = 914
    EboxRepeats = 915
    EboxCountsAtTargetTemp = 916
    EboxGradientTemp = 917
    EboxTargetTemp = 918
    EboxCountsAtTargetHv = 919
    EboxGradientHv = 920
    EboxTargetHv = 921
    # New attributes

    # -----------------------------------------------------------------------------
    # Keithley 2400 SourceMeter Attributes
    # -----------------------------------------------------------------------------
    ExternalADCAutoRange = 930
    ExternalADCCurrentRange = 931
    ExternalADCComms = 932
    ExternalADCFourWireMode = 933
    ExternalADCCurrentCompliance = 934
    ExternalADCVoltageBias = 935
    ExternalADCMode = 936

    # -----------------------------------------------------------------------------
    # Chopper418
    # -----------------------------------------------------------------------------
    ChopperFrequency = 940
    # Instead of setting the chopper frequency, the user can set the DAC value (not sure why someone might do that).
    ChopperDACValue = 941
    # States{0:'off', 1:'on (local)', 2:'on (remote)', 3:'off (remote)'
    ChopperState = 942
    # ChopperDACFromADC When the chopper is in local mode, the frequency is driven by the
    # potentiometer. When in remote mode it is driven from a DAC. To find the DAC value that
    # corresponds most closely to the potentiometer, send the ChopperDACFromADC token. This
    # will take an ADC reading from the potentiometer and convert this to a DAC value
    ChopperDACFromADC = 943

    # -----------------------------------------------------------------------------
    # Miscellaneous attributes
    # -----------------------------------------------------------------------------
    biSettleDelay = 1000  # noqa: N815 - spelling of the SDK token list
    biMin = 1001  # noqa: N815 - spelling of the SDK token list
    biMax = 1002  # noqa: N815 - spelling of the SDK token list
    biParkPos = 1003  # noqa: N815 - spelling of the SDK token list
    biInput = 1004  # noqa: N815 - spelling of the SDK token list
    biCurrentInput = 1005  # noqa: N815 - spelling of the SDK token list
    biMoveWithWavelength = 1006  # noqa: N815 - spelling of the SDK token list
    biHasSetupWindow = 1007  # noqa: N815 - spelling of the SDK token list
    biHasAdvancedWindow = 1008  # noqa: N815 - spelling of the SDK token list
    biDescriptor = 1009  # noqa: N815 - spelling of the SDK token list
    biParkOffset = 1010  # noqa: N815 - spelling of the SDK token list
    biProductName = 1011  # noqa: N815 - spelling of the SDK token list

    # -----------------------------------------------------------------------------
    # System attributes
    # -----------------------------------------------------------------------------
    SysStopCount = 9000
    SysDarkIIntegrationTime = 9001
    Sys225_277Input = 9002

    # -----------------------------------------------------------------------------
    # Bentham Hardware Types
    # -----------------------------------------------------------------------------
    BenInterface = 10000
    BenSAM = 10001
    BenSlit = 10002
    BenFilterWheel = 10003
    BenADC = 10004
    BenPREAMP = 10005
    BenACAMP = 10006
    BenDCAMP = 10007
    BenPOSTAMP = 10012
    BenRelayUnit = 10008
    BenMono = 10009
    BenAnonDevice = 10010
    BenCamera = 10020
    BenDiodeArray = 10021
    BenORM = 10022
    BenEBox_Monitor = 10023

    BenUnknown = 10011
