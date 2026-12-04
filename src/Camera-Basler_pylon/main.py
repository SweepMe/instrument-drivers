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
# * Module: Camera
# * Instrument: Basler pylon

"""SweepMe! driver that takes pictures with Basler cameras through the pylon SDK (pypylon)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pypylon import genicam, pylon
from pysweepme import EmptyDevice, debug
from pysweepme.commands import command

SWEEP_MODES = ["None", "Exposure time in s", "Gain"]

FILE_FORMATS: dict[str, Any] = {
    "jpeg": pylon.ImageFileFormat_Jpeg,
    "png": pylon.ImageFileFormat_Png,
    "bmp": pylon.ImageFileFormat_Bmp,
    "tiff": pylon.ImageFileFormat_Tiff,
    "raw": pylon.ImageFileFormat_Raw,
}

GAIN_MIN = 0
GAIN_MAX = 24
EXPOSURE_MIN_US = 34
EXPOSURE_MAX_US = 2000000
GAMMA_MIN = 0
GAMMA_MAX = 3.99998
WIDTH_MAX = 1920
HEIGHT_MAX = 1080
GRAB_TIMEOUT_MS = 5000


class Device(EmptyDevice):
    """Driver for Basler cameras, selected by their model name as port."""

    def __init__(self) -> None:
        """Define the returned variables."""
        super().__init__()

        self.shortname = "Basler"  # short name will be shown in the sequencer
        self.variables = ["path"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

        self.gui_parameters: dict[str, Any] = {}
        self.instance_key: str = ""
        self.sweepmode: str = "None"

        # Acquisition Parameters
        self.trigger_source: str = "Software"
        self.gain: float = 0
        self.exposure_time_s: float = 0
        self.image_width: int = 0
        self.image_height: int = 0
        self.offset_x: int = 0
        self.offset_y: int = 0
        self.file_format: str = "jpeg"

        # Image Parameters
        self.preset: str = ""
        self.gamma: float = 0
        self.balance_ratio_red: float = 0
        self.balance_ratio_green: float = 0
        self.balance_ratio_blue: float = 0

        self.save_path: str = ""
        self.progress: int = 0
        self.progress_digits: int = 3

        # Camera parameters
        self.camera_name: str = ""
        self.tlf = pylon.TlFactory.GetInstance()
        self.cameras_dict: dict[str, Any] = {}
        self.camera: Any = None

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "SweepMode": SWEEP_MODES,
            "Trigger": ["Software"],
            "PixelFormat": "",
            "FileFormat": list(FILE_FORMATS),
            "Gamma": 1,
            "ExposureTime": 10,
            "Gain": 1,
            "Preset": [
                "Off",
                "Daylight5000K (Gamma * 0.45)",
                "Daylight6500K (Gamma * 0.45)",
                "Tungsten2800K (Gamma * 0.45)",
            ],
            "ImageWidth": 1920,
            "ImageHeight": 1080,
            "ImageOffsetX": 0,
            "ImageOffsetY": 0,
            "BalanceRatioRed": 2.1731,
            "BalanceRatioGreen": 1.0,
            "BalanceRatioBlue": 1.94409,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the selections and set the variables that depend on the sweep mode."""
        self.gui_parameters = parameters
        self.camera_name = str(parameters.get("Port", "")).strip()
        self.sweepmode = str(parameters.get("SweepMode", "None"))

        self.variables = ["path"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

        if self.sweepmode == "Exposure time in s":
            self.variables.append("Exposure time")
            self.units.append("s")
            self.plottype.append(True)
            self.savetype.append(True)

        elif self.sweepmode == "Gain":
            self.variables.append("Gain")
            self.units.append("")
            self.plottype.append(True)
            self.savetype.append(True)

    # check_driver: ignore DC004 - a hook of the Camera module
    def find_ports(self) -> list[str]:
        """Return the model names of the available cameras."""
        self._update_cameras_dict()
        return list(self.cameras_dict.keys())

    def connect(self) -> None:
        """Open the camera, shared between driver instances that use the same camera."""
        self.instance_key = f"{self.shortname}_{self.camera_name}"

        if self.instance_key not in self.device_communication:
            self._update_cameras_dict()
            if self.camera_name not in self.cameras_dict:
                available = ", ".join(self.cameras_dict) or "none"
                msg = f"Camera '{self.camera_name}' not found. Available cameras: {available}."
                raise ConnectionError(msg)
            try:
                self.camera = pylon.InstantCamera(self.tlf.CreateDevice(self.cameras_dict[self.camera_name]))
            except Exception as e:
                msg = f"Error creating the camera object for camera '{self.camera_name}'."
                raise ConnectionError(msg) from e

            # Register camera in device_communication
            self.device_communication[self.instance_key] = self.camera
        else:
            self.camera = self.device_communication[self.instance_key]

        try:
            self.camera.Open()
        except Exception as e:
            msg = f"Error opening connection to camera: {self.camera_name}"
            raise ConnectionError(msg) from e

    def disconnect(self) -> None:
        """Close the camera and unregister it in device_communication."""
        if self.instance_key in self.device_communication:
            self.camera.Close()

            # Unregister camera in device_communication
            self.device_communication.pop(self.instance_key)

    def initialize(self) -> None:
        """Reset the image counter."""
        self.progress = 0
        self.progress_digits = 3

    def configure(self) -> None:
        """Convert the GUI parameters and configure the camera."""
        self._read_gui_parameters()

        self.set_gain(self.gain)
        self.set_exposure(self.exposure_time_s)
        self.set_gamma(self.gamma)
        self.set_roi(self.image_width, self.image_height, self.offset_x, self.offset_y)
        self.set_balance_ratio(self.balance_ratio_red, self.balance_ratio_green, self.balance_ratio_blue)

    def apply(self) -> None:
        """Apply the sweep value to exposure time or gain."""
        self.value = float(self.value)

        if self.sweepmode == "Exposure time in s":
            self.set_exposure(self.value)

        elif self.sweepmode == "Gain":
            self.set_gain(self.value)

    def measure(self) -> None:
        """Capture an image and save it in the temporary folder of the run."""
        self.progress += 1
        file_name = f"BASLER_{self.progress:0{self.progress_digits}d}.{self.file_format}"
        self.save_path = str(Path(self.tempfolder) / file_name)
        self.take_image(self.save_path, self.file_format)

    def call(self) -> str | tuple[str, float]:
        """Return the path to the saved image and the swept value, if any."""
        if self.sweepmode == "Exposure time in s":
            return self.save_path, self.get_exposure()

        if self.sweepmode == "Gain":
            return self.save_path, self.get_gain()

        return self.save_path

    # --- communication commands ---------------------------------------------

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return vendor, model and serial number of the camera."""
        info = self.camera.GetDeviceInfo()
        return f"{info.GetVendorName()} {info.GetModelName()} {info.GetSerialNumber()}"

    @command
    def set_gain(self, gain: float) -> None:
        """Switch automatic gain off and set the gain, limited to 0 to 24."""
        # Make sure Auto Function is off to write values:
        self.camera.GainAuto.Value = "Off"

        if gain < GAIN_MIN:
            gain = GAIN_MIN
            self.message_box(f"The gain was set to its lower limit: gain = {GAIN_MIN}")
        elif gain > GAIN_MAX:
            gain = GAIN_MAX
            self.message_box(f"The gain was set to its upper limit: gain = {GAIN_MAX}")

        self.camera.Gain.Value = gain

    @command(returns=("gain",), reads="setpoint")
    def get_gain(self) -> float:
        """Return the gain."""
        return float(self.camera.Gain.Value)

    @command
    def set_exposure(self, exposure_time: float) -> None:
        """Switch automatic exposure off and set the exposure time in s, limited to 34 us to 2 s."""
        # Make sure Auto Function is off to write values:
        self.camera.ExposureAuto.Value = "Off"

        exposure = exposure_time * 1e6  # microseconds
        if exposure < EXPOSURE_MIN_US:
            exposure = EXPOSURE_MIN_US
            self.message_box(
                f"The exposure time was set to its lower limit: exposure time = {EXPOSURE_MIN_US / 1e6} s",
            )
        elif exposure > EXPOSURE_MAX_US:
            exposure = EXPOSURE_MAX_US
            self.message_box(
                f"The exposure time was set to its upper limit: exposure time = {EXPOSURE_MAX_US / 1e6} s",
            )
        self.camera.ExposureTime.Value = exposure

    @command(returns=("exposure_time",), reads="setpoint")
    def get_exposure(self) -> float:
        """Return the exposure time in s."""
        return self.camera.ExposureTime.Value / 1e6

    @command
    def set_gamma(self, gamma: float) -> None:
        """Set the gamma factor, limited to 0 to 3.99998."""
        if gamma < GAMMA_MIN:
            gamma = GAMMA_MIN
            self.message_box(f"The gamma factor was set to its lower limit: gamma = {GAMMA_MIN}")
        elif gamma > GAMMA_MAX:
            gamma = GAMMA_MAX
            self.message_box(f"The gamma factor was set to its upper limit: gamma = {GAMMA_MAX}")
        self.camera.Gamma.Value = gamma

    @command
    def set_roi(self, width: int, height: int, offset_x: int, offset_y: int) -> None:
        """Set the region of interest in pixels, limited to 1920 x 1080."""
        if width + offset_x > WIDTH_MAX:
            if width > WIDTH_MAX:
                width = WIDTH_MAX
                self.message_box(f"The image width was changed to the maximal size of {WIDTH_MAX} pixels.")

            offset_x = WIDTH_MAX - width
            self.message_box(
                f"Image width and x-offset cannot exceed the maximal image width of {WIDTH_MAX} pixels. "
                f"The offset was reduced accordingly.",
            )

        if height + offset_y > HEIGHT_MAX:
            if height > HEIGHT_MAX:
                height = HEIGHT_MAX
                self.message_box(f"The image height was changed to the maximal size of {HEIGHT_MAX} pixels.")

            offset_y = HEIGHT_MAX - height
            self.message_box(
                f"Image height and y-offset cannot exceed the maximal image height of {HEIGHT_MAX} pixels. "
                f"The offset was reduced accordingly.",
            )

        # Reset the offsets first so that the new size is accepted
        self.camera.OffsetX.Value = 0
        self.camera.OffsetY.Value = 0

        self.camera.Width.Value = width
        self.camera.Height.Value = height
        self.camera.OffsetX.Value = offset_x
        self.camera.OffsetY.Value = offset_y

    @command
    def set_balance_ratio(self, red: float, green: float, blue: float) -> None:
        """Set the white-balance ratios of the red, green and blue channel.

        The white-balance nodes exist only on color cameras; mono cameras and the Basler camera emulator do not
        provide them, so the settings are skipped there.
        """
        try:
            self.camera.BalanceRatioSelector.Value = "Red"
            self.camera.BalanceRatio.Value = red
            self.camera.BalanceRatioSelector.Value = "Green"
            self.camera.BalanceRatio.Value = green
            self.camera.BalanceRatioSelector.Value = "Blue"
            self.camera.BalanceRatio.Value = blue
        except genicam.LogicalErrorException:
            debug("Basler: this camera has no white-balance control (mono camera or emulator); skipping it.")

    @command(kind="run")
    def take_image(self, path: str, file_format: str) -> None:
        """Grab one image and save it at path in the given file format: jpeg, png, bmp, tiff or raw."""
        if file_format not in FILE_FORMATS:
            msg = f"File format must be one of {', '.join(FILE_FORMATS)}, not '{file_format}'."
            raise ValueError(msg)

        img = pylon.PylonImage()
        try:
            self.camera.StartGrabbingMax(1)
            while self.camera.IsGrabbing():
                grab_result = self.camera.RetrieveResult(GRAB_TIMEOUT_MS, pylon.TimeoutHandling_ThrowException)
                try:
                    if not grab_result.GrabSucceeded():
                        msg = f"Grabbing failed with error {grab_result.ErrorCode}: {grab_result.ErrorDescription}"
                        raise RuntimeError(msg)
                    img.AttachGrabResultBuffer(grab_result)
                    img.Save(FILE_FORMATS[file_format], path)
                finally:
                    grab_result.Release()
        except Exception as e:
            msg = f"Error capturing image: {e!s}"
            raise RuntimeError(msg) from e

    # --- helpers --------------------------------------------------------------

    def _read_gui_parameters(self) -> None:
        """Convert and check the GUI parameters."""
        parameters = self.gui_parameters

        if self.sweepmode not in SWEEP_MODES:
            msg = f"SweepMode must be one of {', '.join(SWEEP_MODES)}, not '{self.sweepmode}'."
            raise ValueError(msg)

        # Acquisition Parameters
        self.trigger_source = str(parameters.get("Trigger", "Software"))
        self.gain = float(parameters.get("Gain", 1))
        self.exposure_time_s = float(parameters.get("ExposureTime", 10))
        self.image_width = int(parameters.get("ImageWidth", 1920))
        self.image_height = int(parameters.get("ImageHeight", 1080))
        self.offset_x = int(parameters.get("ImageOffsetX", 0))
        self.offset_y = int(parameters.get("ImageOffsetY", 0))
        self.file_format = str(parameters.get("FileFormat", "jpeg"))
        if self.file_format not in FILE_FORMATS:
            msg = f"FileFormat must be one of {', '.join(FILE_FORMATS)}, not '{self.file_format}'."
            raise ValueError(msg)

        # Image Parameters
        self.preset = str(parameters.get("Preset", "Off"))
        self.gamma = float(parameters.get("Gamma", 1))
        self.balance_ratio_red = float(parameters.get("BalanceRatioRed", 2.1731))
        self.balance_ratio_green = float(parameters.get("BalanceRatioGreen", 1.0))
        self.balance_ratio_blue = float(parameters.get("BalanceRatioBlue", 1.94409))

    def _update_cameras_dict(self) -> None:
        """Enumerate the connected cameras by model name, also for find_ports()."""
        self.cameras_dict = {}
        for cam in self.tlf.EnumerateDevices():
            self.cameras_dict[cam.GetModelName()] = cam
