# This Device Class is published under the terms of the MIT License.
# Required Third Party Libraries, which are included in the Device Class
# package for convenience purposes, may have a different license. You can
# find those in the corresponding folders or contact the maintainer.
#
# MIT License
#
# Copyright (c) 2022-2026 SweepMe! GmbH (sweep-me.net)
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
# * Module: Logger
# * Instrument: WebSocket

"""SweepMe! driver that returns the messages a WebSocket server sends."""

from __future__ import annotations

import queue
import threading
from typing import Annotated, Any

import websocket  # websocket-client package, vendored in libraries/
from pysweepme.commands import Range, Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice
from pysweepme.ErrorMessage import debug

DEFAULT_URL = "ws://localhost:8765"
THREAD_JOIN_TIMEOUT_S = 5.0  # longest wait in disconnect() for the receiving thread to end

Seconds = Annotated[float, Unit("s"), Range(0, None)]


class Device(EmptyDevice):
    """Driver that connects to a WebSocket server and returns one received message per measurement point."""

    def __init__(self) -> None:
        """Define the returned variable and the defaults of all attributes."""
        super().__init__()

        self.shortname = "WebSocket"

        self.variables = ["Message"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

        # raw GUI values
        self.gui_parameters: dict[str, Any] = {}
        self.port_string: str = DEFAULT_URL
        self.start_message: str = ""
        self.query_message: str = ""

        # numbers taken from the GUI values by initialize and configure
        self.header_lines: int = 0
        self.message_timeout: float = 3.0

        self.ws: websocket.WebSocketApp | None = None
        self.ws_thread: threading.Thread | None = None
        self.messages: queue.Queue[str] = queue.Queue()
        self.msg: str = ""

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ARG002
        """Return the GUI fields with their defaults."""
        return {
            "Port": DEFAULT_URL,
            "Discard header lines": 0,
            "Send start message": "",
            "Send query message": "",
            "Timeout in s": 3.0,
        }

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the user's selections; numbers are converted in initialize() and configure()."""
        self.gui_parameters = parameters
        self.port_string = parameters.get("Port", DEFAULT_URL)
        self.start_message = parameters.get("Send start message", "")
        self.query_message = parameters.get("Send query message", "")

        self.variables = ["Message"]
        self.units = [""]
        self.plottype = [False]
        self.savetype = [True]

    def connect(self) -> None:
        """Open the WebSocket connection in a thread of its own that collects the received messages."""
        self.messages = queue.Queue()
        self.ws = websocket.WebSocketApp(
            self.port_string,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )
        self.ws_thread = threading.Thread(target=self.ws.run_forever, name="Logger-PC_WebSocket", daemon=True)
        self.ws_thread.start()

    def disconnect(self) -> None:
        """Close the WebSocket connection and wait for the receiving thread to end."""
        if self.ws is not None:
            self.ws.close()
            self.ws = None
        if self.ws_thread is not None:
            self.ws_thread.join(timeout=THREAD_JOIN_TIMEOUT_S)
            if self.ws_thread.is_alive():
                debug(f"Logger-PC_WebSocket: receiving thread did not end within {THREAD_JOIN_TIMEOUT_S} s.")
            self.ws_thread = None

    def initialize(self) -> None:
        """Discard the header messages the server sends at the beginning."""
        self._convert_parameters()
        for i in range(self.header_lines):
            msg = self.fetch_message(self.message_timeout)
            debug(f"Logger-PC_WebSocket: header line {i}: {msg}")

    def configure(self) -> None:
        """Convert and check the GUI values, also when a {...} value changed during the run."""
        self._convert_parameters()

    def request_result(self) -> None:
        """Send the query message, if one is given, so that the server sends the next message."""
        if self.query_message != "":
            self.send_message(self.query_message)

    def read_result(self) -> None:
        """Wait for the next received message."""
        self.msg = self.fetch_message(self.message_timeout)

    def call(self) -> str:
        """Return the received message."""
        return self.msg

    # --- communication commands ---------------------------------------------

    @command(kind="run")
    def send_message(self, message: str) -> None:
        """Send a text message to the WebSocket server."""
        if self.ws is None:
            msg = "The WebSocket is not connected, call connect() first."
            raise RuntimeError(msg)
        self.ws.send(message)

    @command(returns=("message",), reads="last")
    def fetch_message(self, timeout: Seconds) -> str:
        """Return the oldest received message that was not returned yet, waiting up to the timeout for one."""
        try:
            return self.messages.get(block=True, timeout=timeout)
        except queue.Empty:
            msg = f"No message received from the WebSocket {self.port_string} within {timeout} s."
            raise TimeoutError(msg) from None

    # --- helpers ------------------------------------------------------------

    def _convert_parameters(self) -> None:
        """Convert the number of header lines and the timeout from the GUI values."""
        header_lines = self.gui_parameters.get("Discard header lines", 0)
        try:
            self.header_lines = int(header_lines)
        except (TypeError, ValueError, OverflowError):
            debug(f"Logger-PC_WebSocket: Discard header lines '{header_lines}' is not an integer, set to 0.")
            self.header_lines = 0

        timeout = self.gui_parameters.get("Timeout in s", 3.0)
        try:
            self.message_timeout = float(timeout)
        except (TypeError, ValueError):
            msg = f"Timeout in s must be a number, not '{timeout}'."
            raise ValueError(msg) from None
        if not self.message_timeout >= 0:
            msg = f"Timeout in s must be 0 or more, not {timeout}."
            raise ValueError(msg)

    def _on_open(self, ws: websocket.WebSocketApp) -> None:
        """Send the start message when the connection is open (called by the receiving thread)."""
        if self.start_message != "":
            ws.send(self.start_message)

    def _on_message(self, _ws: websocket.WebSocketApp, message: str) -> None:
        """Keep a received message for read_result (called by the receiving thread).

        A binary frame arrives as bytes and is kept as it is.
        """
        self.messages.put(message)

    def _on_error(self, _ws: websocket.WebSocketApp, error: Exception) -> None:
        """Write an error of the connection to the debug log (called by the receiving thread)."""
        debug("WebSocket error", error)

    def _on_close(self, _ws: websocket.WebSocketApp, close_status_code: int | None, close_msg: str | None) -> None:
        """Write the reason of a closed connection to the debug log (called by the receiving thread)."""
        if close_status_code or close_msg:
            debug(f"WebSocket closed, status code: {close_status_code}, message: {close_msg}")
