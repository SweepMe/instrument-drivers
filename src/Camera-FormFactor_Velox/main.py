# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2025-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Camera
# * Instrument: FormFactor Velox

"""SweepMe! driver for the cameras of FormFactor Velox wafer probers."""

from __future__ import annotations

import os
import time
from typing import Annotated, Any, Literal

import velox
from pysweepme.commands import Selector, command
from pysweepme.EmptyDeviceClass import EmptyDevice

# Camera mount positions of the Velox station
CameraName = Annotated[
    Literal["Scope", "Platen", "Chuck", "ContactView", "eVue1", "eVue2", "eVue3"],
    Selector(),
]

# What SnapImage saves: GUI and command label -> SnapShotMode of Velox
ImageType = Literal["Raw image", "Screenshot"]
IMAGE_TYPES: dict[str, int] = {
    "Raw image": 0,
    "Screenshot": 1,
    # "Both": 2 is not implemented, as SweepMe! would receive two files
}

CAMERAS: tuple[str, ...] = ("Scope", "Platen", "Chuck", "ContactView", "eVue1", "eVue2", "eVue3")
FILE_FORMATS: tuple[str, ...] = ("bmp", "jpg", "png")

DEFAULT_SOCKET = 1412


class Device(EmptyDevice):
    """Driver for the cameras of FormFactor Velox wafer probers."""

    def __init__(self) -> None:
        """Define the returned variables and the default connection."""
        super().__init__()

        self.shortname = "Velox"

        self.variables = ["path"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

        # Device communication
        self.ip_address: str = "localhost"
        self.target_socket: int = DEFAULT_SOCKET
        self.msg_server: velox.MessageServerInterface | None = None

        # GUI parameters as given by the user
        self.camera_label: str = "Scope"
        self.image_type_label: str = "Raw image"
        self.file_format_label: str = "bmp"

        # Measurement parameters, converted in configure()
        self.camera: str = "Scope"
        self.image_type: str = "Raw image"
        self.file_format: str = "bmp"

        self.progress: int = 0
        self.progress_digits: int = 4  # allows up to 9999 images
        self.save_name: str = ""
        self.save_folder: str = ""
        """If Velox runs on a different computer, the save folder must be a shared folder."""

        self.save_path: str = ""
        self.keep_only_last: bool = False

        self.light_settle_time: float = 0.0
        """Wait time in s after switching the camera light on, so that the image brightness is stable."""

    def __del__(self) -> None:
        """Close the connection to Velox before the instance is deleted."""
        self.disconnect_from_velox()

    @staticmethod
    def find_ports() -> list[str]:
        """Return a placeholder to enter an IP address and socket."""
        return ["localhost", "IP:xxx.xxx.xxx.xxx; Port:xxxx"]

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "FileFormat": list(FILE_FORMATS),
            "KeepLast": False,
            "Camera": list(CAMERAS),
            "Mode": list(IMAGE_TYPES),
            "Custom save name": "",
            "Custom save folder": "",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections."""
        self.handle_port_string(parameters.get("Port", "localhost"))
        self.camera_label = str(parameters.get("Camera", "Scope"))
        self.image_type_label = str(parameters.get("Mode", "Raw image"))
        self.file_format_label = str(parameters.get("FileFormat", "bmp"))
        self.save_name = str(parameters.get("Custom save name", ""))
        self.save_folder = str(parameters.get("Custom save folder", ""))
        self.keep_only_last = bool(parameters.get("KeepLast", False))

    def handle_port_string(self, port_string: str) -> None:
        """Extract IP address and socket from the port string."""
        port_string = port_string.strip().lower()
        self.target_socket = DEFAULT_SOCKET

        if "localhost" in port_string:
            self.ip_address = "localhost"
        elif "port" in port_string:
            self.ip_address = port_string.split(";")[0].split(":")[1].strip()
            self.target_socket = int(port_string.split(";")[1].split(":")[1].strip())
        elif "ip" in port_string:
            self.ip_address = port_string.split("ip:")[1].strip()
        else:
            # Try to interpret the port string as an IP address
            self.ip_address = port_string.strip()

    def connect(self) -> None:
        """Connect to the Velox message server."""
        self.connect_to_velox()

    def disconnect(self) -> None:
        """Disconnect from the Velox message server."""
        self.disconnect_from_velox()

    def initialize(self) -> None:
        """Reset the image counter."""
        self.progress = 0

    def configure(self) -> None:
        """Check the GUI selections and convert them."""
        if self.camera_label not in CAMERAS:
            msg = f"Camera '{self.camera_label}' is not supported. Choose one of: {', '.join(CAMERAS)}."
            raise ValueError(msg)
        self.camera = self.camera_label

        if self.image_type_label not in IMAGE_TYPES:
            msg = f"Mode '{self.image_type_label}' is not supported. Choose one of: {', '.join(IMAGE_TYPES)}."
            raise ValueError(msg)
        self.image_type = self.image_type_label

        file_format = self.file_format_label.lower()
        if file_format not in FILE_FORMATS:
            msg = f"File format '{self.file_format_label}' is not supported. Choose one of: {', '.join(FILE_FORMATS)}."
            raise ValueError(msg)
        self.file_format = file_format

    def measure(self) -> None:
        """Take an image of the selected camera."""
        self.progress += 1
        self.save_path = self.save_image(self.camera)

    def call(self) -> str:
        """Return the path of the saved image."""
        return self.save_path

    # --- Communication commands ---

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the version of the Velox software."""
        return str(velox.ReportSoftwareVersion())

    @command(kind="run")
    def snap_image(self, camera: CameraName, path: str, image_type: ImageType) -> None:
        """Save the current image of a camera to a file; the file format follows the extension of the path."""
        velox.SnapImage(camera, path, IMAGE_TYPES[image_type])

    @command
    def set_camera_light(self, camera: CameraName, light: bool) -> None:
        """Switch the light of a camera on or off, leaving shutter, gain and other light settings unchanged."""
        velox.SetCameraLight(camera, int(light))

    @command(returns=("image_path",), composite=True)
    def save_image(self, camera: CameraName) -> str:
        """Switch the camera light on, save an image of the camera, switch the light off and return the file path."""
        file_name = self.save_name if self.save_name else f"Velox_{camera}"
        if not self.keep_only_last:
            # Without a running number, every image overwrites the previous one
            file_name += f"_{self.progress:0{self.progress_digits}d}"

        base_path = self.save_folder if self.save_folder else self.tempfolder
        save_path = f"{base_path}{os.sep}{file_name}.{self.file_format}"

        # Switch the light on only for the capture; the finally block turns it off again even if the snap fails
        self.set_camera_light(camera, light=True)
        try:
            time.sleep(self.light_settle_time)
            self.snap_image(camera, save_path, self.image_type)
        finally:
            self.set_camera_light(camera, light=False)

        return save_path

    # --- Helpers ---

    def connect_to_velox(self) -> None:
        """Open the connection to the Velox message server, if it is not open yet."""
        if self.msg_server is not None:
            return

        try:
            self.msg_server = velox.MessageServerInterface(self.ip_address, self.target_socket).__enter__()
        except Exception as e:
            if "The connection to the Velox Message Server was refused." in str(e):
                msg = "Unable to connect to the Velox software. Start Velox and try again."
                raise ConnectionError(msg) from e

            if isinstance(e, OSError):
                # Any other socket error, e.g. WinError 10049 for an address that does not exist on this computer.
                msg = (
                    f"Unable to reach the Velox message server at '{self.ip_address}:{self.target_socket}'. "
                    "Check the Port field: use 'localhost' if Velox runs on this computer, or "
                    "'IP:xxx.xxx.xxx.xxx; Port:xxxx' for a remote Velox PC."
                )
                raise ConnectionError(msg) from e

            raise

    def disconnect_from_velox(self) -> None:
        """Close the connection to the Velox message server."""
        if self.msg_server is not None:
            self.msg_server.__exit__(None, None, None)
            self.msg_server = None
