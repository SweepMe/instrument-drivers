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

# The file "ipconnection.py" in the libs folder was provided by Accurion GmbH and is not part of above license.

# SweepMe! driver
# * Module: Logger
# * Instrument: Accurion ep4

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from pysweepme.commands import command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.FolderManager import addFolderToPATH

addFolderToPATH()

import ipconnection  # noqa: E402

DEFAULT_ADDRESS = "127.0.0.1"  # localhost
DEFAULT_PORT = 55200
POLLING_INTERVAL_S = 1.0
RESULT_EXTENSION = ".ds.dat"
RESULT_EXTENSIONS = [".ds.dat", ".dsinfo.xml", ".ds.png"]


class Device(EmptyDevice):
    """Driver for the Accurion ep4 ellipsometer: starts a measurement, waits for it and returns the result file."""

    def __init__(self) -> None:
        """Define the variable and the defaults."""
        super().__init__()

        self.shortname = "ep4"
        self.variables = ["File path"]
        self.units = [""]
        self.plottype = [True]
        self.savetype = [True]

        self.file_suffix: str = "_myparameter"
        self.port_string: str = f"{DEFAULT_ADDRESS}:{DEFAULT_PORT}"
        self.ip_address: str = DEFAULT_ADDRESS
        self.ip_port: Any = DEFAULT_PORT
        self.ep4: Any = None
        self.result_ds_file: str = ""
        self.result_ds_file_renamed: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the address of the ep4 software and the file suffix."""
        return {
            "Port": f"{DEFAULT_ADDRESS}:{DEFAULT_PORT}",
            "File suffix": "_myparameter",
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the file suffix and split the port into address and port number."""
        self.file_suffix = str(parameters.get("File suffix", ""))

        self.port_string = str(parameters.get("Port", f"{DEFAULT_ADDRESS}:{DEFAULT_PORT}"))
        address, _, port = self.port_string.partition(":")
        self.ip_address = address.strip() or DEFAULT_ADDRESS
        self.ip_port = port.strip() or DEFAULT_PORT

    def connect(self) -> None:
        """Connect to the ep4 control software."""
        try:
            port = int(self.ip_port)
        except ValueError:
            msg = f"Port '{self.port_string}' must be <address>:<port number>, e.g. {DEFAULT_ADDRESS}:{DEFAULT_PORT}."
            raise ValueError(msg) from None
        self.ep4 = ipconnection.IPConnection(self.ip_address, port)

    def disconnect(self) -> None:
        """Close the connection."""
        if self.ep4 is not None:
            self.ep4.close()

    def reconfigure(self, parameters: dict[str, Any], keys: list[str]) -> None:
        """Take over a new file suffix set with the {...} parameter syntax."""
        if "File suffix" in keys:
            self.file_suffix = str(parameters.get("File suffix", self.file_suffix))

    def measure(self) -> None:
        """Start a measurement, wait until it is finished, save the result and add the suffix to its files."""
        self.result_ds_file_renamed = ""
        self.start_measurement()

        while self.is_measurement_running():
            if self.is_run_stopped():
                return
            time.sleep(POLLING_INTERVAL_S)

        self.result_ds_file = self.save_result()

        # all result files are renamed by adding the suffix
        filename = self.result_ds_file.removesuffix(RESULT_EXTENSION)
        for extension in RESULT_EXTENSIONS:
            Path(filename + extension).rename(filename + self.file_suffix + extension)
        self.result_ds_file_renamed = filename + self.file_suffix + RESULT_EXTENSION

    def call(self) -> list[str]:
        """Return the path of the renamed result file."""
        return [self.result_ds_file_renamed]

    # --- Commands ---

    @command(kind="run")
    def start_measurement(self) -> None:
        """Switch off the sample dialog prompt and start a measurement."""
        self.ep4.__set_sample_dialog_prompt__()
        self.ep4.__measurement_start__()

    @command(returns=("measurement_running",), reads="state")
    def is_measurement_running(self) -> bool:
        """Return whether a measurement is running."""
        return bool(self.ep4.__measurement_query_state__())

    @command(returns=("result_file",), reads="last")
    def save_result(self) -> str:
        """Save the result of the last measurement and return the path of its .ds.dat file."""
        return self.ep4.__measurement_save_result__(False)
