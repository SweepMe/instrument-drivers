"""Client of the LPTlib server (pylptlib-4200SCS, src/tcp_server) that runs on the Keithley 4200-SCS.

Each request is one JSON line on a new TCP connection; the server answers with one line and closes the connection.
The protocol is unchanged, so this client works with every server version.

Robustness (2026-12-15): a request whose connection fails is sent again, so a short network glitch does not stop a
measurement. A failed connect is always retried, because the server has not seen the request. A failure after the
request was sent is retried only for calls that may run twice (reads, setters with the same value, resets), see
RESEND_SAFE: a sweep or a pulse train must not run twice. Errors the server reports (RemoteException) are never
retried.
"""

import asyncio
import builtins
import json
import logging

# As SweepMe! 1.5.5 does not come with tblib, we only use it
# if it is available
try:
    from tblib import Traceback
    tblib_imported = True
except ModuleNotFoundError:
    tblib_imported = False

from six import reraise


logger = logging.getLogger("TCPClientProxy")

CONNECT_TIMEOUT_S = 5.0
"""Seconds to wait for the TCP connect; Windows itself gives up only after about 21 s."""

ATTEMPTS = 3
"""Attempts per request, the first one included."""

RETRY_DELAYS_S = (0.5, 2.0)
"""Seconds to wait before the second and the third attempt."""

# No timeout for the answer: an LPTlib call can take long (a long sweep, slow integration with auto range). A broken
# connection still ends the read with an OSError, which is handled.

RESEND_SAFE = frozenset({
    # reads
    "intgv", "intgi", "read_measurement", "getinstid", "pulse_exec_status", "pulse_chan_status",
    # setters: sending the same value twice gives the same state
    "forcev", "forcei", "limitv", "limiti", "rangei", "lorangei", "setmode", "rpm_config", "adelay",
    "pulse_output", "pulse_limits", "pulse_ranges", "pulse_source_timing", "pulse_meas_timing",
    # resets: running them again resets again
    "initialize", "devint", "tstsel", "tstdsl", "clrscn", "reset_measurement_cache",
})
"""Functions that may be sent again after the request reached the server. All others (e.g. asweepv, asweepi,
prepare_measurement, pulse_exec, pulse_sweep_linear, pulse_load) are sent again only when the connect failed."""

# OSError covers ConnectionError, TimeoutError (Python >= 3.11), socket errors and "[WinError 121]" of the Windows
# proactor event loop; asyncio.TimeoutError is no OSError before Python 3.11.
NETWORK_ERRORS = (OSError, asyncio.TimeoutError)


class RemoteException(Exception):
    """
    A generic exception that is raised when the server-side code encountered an exception. As there is no universal
    specification on how an exception (in particular custom exception) looks like and can be created, we have
    to use a generic one and print the original traceback and exception type as the message.
    """


class RemoteVar:
    def __init__(self, variable_reference_name):
        self._variable_reference_name = variable_reference_name


class Proxy:
    _target_class: str

    def __init__(self, address: str, port: int, target_class: str):
        self.loop = asyncio.new_event_loop()
        self._target_class = target_class
        self.address = address
        self.port = port
        # names the server reported as callable, so that each call needs one request instead of two
        self._callables = set()

    def __del__(self):
        # __dict__ instead of self.loop: __getattr__ would send a request if __init__ failed before setting it
        loop = self.__dict__.get("loop")
        if loop is not None:
            loop.close()

    def _convert_argument_from_json(self, arg):
        if isinstance(arg, list):
            return [self._convert_argument_from_json(element) for element in arg]
        arg_type = arg["type"]
        arg_value = arg["value"]
        if arg_type == "RemoteVar":
            return RemoteVar(arg_value)
        elif arg_type == "NoneType":
            return None
        return getattr(builtins, arg_type)(arg_value)

    def _convert_argument_to_json(self, arg):
        # tuples become lists in json anyway, so treat them the same here
        if isinstance(arg, list) or isinstance(arg, tuple):
            return [self._convert_argument_to_json(element) for element in arg]
        arg_type = type(arg).__name__
        # complex types are not transferred but saved locally and only a reference is sent back
        if arg_type == "RemoteVar":
            arg = arg._variable_reference_name
        return {
            "type": arg_type,
            "value": arg
        }

    async def _async_send_to_server(self, command: str, resend_ok: bool, name: str) -> str:
        """Send one request and return the answer line, retrying as described in the module docstring."""
        last_error = None
        attempt = 0
        for attempt in range(ATTEMPTS):
            if attempt > 0:
                logger.warning(
                    f"LPTlib server {self.address}:{self.port}: {name} failed ({last_error!r}), "
                    f"attempt {attempt + 1} of {ATTEMPTS}"
                )
                await asyncio.sleep(RETRY_DELAYS_S[attempt - 1])

            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.address, self.port), CONNECT_TIMEOUT_S
                )
            except NETWORK_ERRORS as e:
                last_error = e
                continue  # the server has not seen the request: always safe to send again

            try:
                writer.write(command.encode("utf-8") + b"\n")
                await writer.drain()
                data = await reader.readline()
                if not data:
                    msg = "the server closed the connection without an answer"
                    raise ConnectionResetError(msg)
                return data.decode("utf-8")
            except NETWORK_ERRORS as e:
                last_error = e
                if not resend_ok:
                    break  # the command may have run already: do not run it twice
            finally:
                writer.close()

        msg = (
            f"Lost connection to the LPTlib server at {self.address}:{self.port} during {name} "
            f"after {attempt + 1} attempt(s): {last_error!r}. Check the network connection to the 4200-SCS and "
            "that the LPTlib server application runs there."
        )
        error_class = ConnectionRefusedError if isinstance(last_error, ConnectionRefusedError) else ConnectionError
        raise error_class(msg) from last_error

    def _send_to_server(self, command: str, resend_ok: bool = False, name: str = "request") -> str:
        result = self.loop.run_until_complete(self._async_send_to_server(command, resend_ok, name))
        return result

    def unpack_result(self, response):
        result = json.loads(response)
        status = result.get("status", "invalid")
        if status == "success":
            return result
        if status == "exception":
            message = result["message"]

            # only used if tblib was imported
            if tblib_imported:
                tb = Traceback.from_dict(result["traceback"]).as_traceback()
            else:
                tb = None

            reraise(
                RemoteException,
                RemoteException(f"Server-side processing failed with {message}"),
                tb,
                )

        raise Exception("Error decoding the response from the server")

    def _make_call(self, function):
        """Return a function that runs `function` of the target class on the server."""
        def handle_call(*args, **kwargs):
            args = args or []
            kwargs = kwargs or {}
            command_json = {
                "class": self._target_class,
                "function": function,
                "args": [self._convert_argument_to_json(arg) for arg in args],
                "kwargs": {k: self._convert_argument_to_json(v) for k, v in kwargs.items()}
            }
            command = json.dumps(command_json)
            logger.debug(f"Request: {command}")
            result = self._send_to_server(command, resend_ok=function in RESEND_SAFE, name=function)
            logger.debug(f"Response: {result}")
            result_json = self.unpack_result(result)
            return self._convert_argument_from_json(result_json["return"])

        return handle_call

    def __getattr__(self, function):
        if function[0] == "_":
            return None

        if function in self.__dict__.get("_callables", ()):
            return self._make_call(function)

        # try to determine if it is an attribute and not a function; asking is always safe to repeat
        command_json = {
            "class": self._target_class,
            "attribute": function
        }
        command = json.dumps(command_json)
        logger.debug(f"Request: {command}")
        result = self._send_to_server(command, resend_ok=True, name=function)
        logger.debug(f"Response: {result}")
        result_json = self.unpack_result(result)
        if result_json["return"]["type"] == "callable":
            self._callables.add(function)
            return self._make_call(function)
        return self._convert_argument_from_json(result_json["return"])
