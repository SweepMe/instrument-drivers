"""Fake connections to the instrument: pysweepme ports, and the transports drivers open themselves.

Every connection writes into the trace and gets its answers from the case's Responder, whatever way the driver talks
to the instrument:

- a pysweepme port from the port manager or from Ports.get_port (only the *_internal hooks of Port are replaced, so
  pysweepme's own write/read rules still apply),
- the raw object behind it at port.port (pyserial or pyvisa), for drivers that bypass the port's methods,
- serial.Serial, socket.socket / socket.create_connection, pyvisa.ResourceManager and requests, for drivers that open
  their own connection (minimalmodbus uses serial.Serial, so it is covered too).

How a connection is set up (port properties, constructor arguments, timeouts, connect) is recorded as P, its other
calls as C, text written as W, bytes as WB, and reads as R or RB.
"""

from __future__ import annotations

import inspect
import time
from collections.abc import Callable
from typing import Any

from recorder import TRACE
from responder import Responder

IDN_PORT_TYPES = ("GPIB", "PXI", "USBTMC", "TCPIP", "SOCKET")  # their get_identification() queries *IDN?
VOLATILE_PORT_PROPERTIES = {"open", "active", "Name", "NrDevices", "debug", "ID", "type", "identification", "resource"}


class Channel:
    """The instrument end of one connection: records what is written and hands out the answer byte by byte."""

    def __init__(self, responder: Responder, *, raw: bool = False) -> None:
        self.responder = responder
        self.raw = raw  # a connection of its own (serial, socket): text answers end with the case's terminator
        self.pending: str | bytes | None = None
        self.queued: list[bytes] = []  # answers to earlier unread queries, kept only with the responder's queue
        self.buffer = b""

    def write_text(self, cmd: str) -> None:
        """Record a text command; unread bytes of an earlier answer are dropped unless answers are queued."""
        TRACE.add("W", cmd)
        self.set_pending(cmd)  # before the store learns cmd: a queued earlier answer reflects the state it was asked in
        self.responder.written(cmd)

    def write_bytes(self, data: bytes) -> None:
        """Record bytes; bytes that are text (e.g. a SCPI command sent over a socket) are also stored as text."""
        data = bytes(data)
        TRACE.add("WB", repr(data))
        text = as_text(data)
        self.set_pending(data)
        if text is not None:
            self.responder.written(text.strip("\r\n"))

    def set_pending(self, cmd: str | bytes) -> None:
        """Make cmd the command to answer; with a queue, the answer of an unread earlier query is fixed now and kept."""
        if self.responder.queue:
            pending = self.pending
            if pending is not None and ("?" in pending if isinstance(pending, str) else b"?" in pending):
                self.queued.append(self.answer_bytes(pending))
        else:
            self.buffer = b""
        self.pending = cmd

    def clear(self) -> None:
        """Drop an unanswered command and unread bytes, like a device clear."""
        self.pending = None
        self.queued = []
        self.buffer = b""

    def answer_bytes(self, pending: str | bytes | None) -> bytes:
        """Return the answer to a command as bytes, with the terminator of a raw connection appended once."""
        if isinstance(pending, bytes):
            text = as_text(pending)
            pending = text.strip("\r\n") if text is not None else pending
        answer = self.responder.answer(pending)
        if self.raw and isinstance(answer, str):
            answer += self.responder.terminator
        return answer.encode("latin-1") if isinstance(answer, str) else bytes(answer)

    def fill(self) -> None:
        """Put the answer to the next unanswered command into the buffer, if the buffer is empty."""
        if not self.buffer:
            if self.queued:
                self.buffer = self.queued.pop(0)
            else:
                pending, self.pending = self.pending, None
                self.buffer = self.answer_bytes(pending)

    def take(self, count: int | None = None) -> bytes:
        """Return count bytes of the answer (fewer if it is shorter), or the rest of it for None."""
        self.fill()
        count = len(self.buffer) if count is None else count
        data, self.buffer = self.buffer[:count], self.buffer[count:]
        return data

    def take_line(self, terminator: bytes = b"\n") -> bytes:
        """Return the answer up to and including the terminator, or all of it if it has none."""
        self.fill()
        end = self.buffer.find(terminator)
        count = len(self.buffer) if end < 0 else end + len(terminator)
        return self.take(count)

    def waiting(self) -> int:
        """Return how many bytes are waiting: the answer to a command once one was sent. A poll takes 1 ms."""
        time.sleep(0.001)  # the fake clock: a driver polling with a timeout gets there, an endless loop is stopped
        if not self.buffer and (self.pending is not None or self.queued):
            self.fill()
        return len(self.buffer)

    def read_text(self) -> str:
        """Read the rest of the answer as text."""
        text = self.take().decode("latin-1")
        TRACE.add("R", text)
        return text

    def read_bytes(self, count: int | None = None, *, pad: bool = False) -> bytes:
        """Read count bytes, or the rest of the answer for None; pad=True fills missing bytes with zeros."""
        data = self.take(count)
        if pad and count is not None:
            data = data.ljust(count, b"\x00")
        TRACE.add("RB", repr(data))
        return data


def as_text(data: bytes) -> str | None:
    """Return bytes as text if they are printable ASCII (with line breaks and tabs), otherwise None."""
    if data and all(32 <= byte < 127 or byte in (9, 10, 13) for byte in data):  # noqa: PLR2004 - printable ASCII
        return data.decode("ascii")
    return None


def binary_values(
    data: bytes,
    datatype: str = "f",
    is_big_endian: bool = False,
    container: Callable[..., object] = list,
) -> Any:  # noqa: ANN401
    """Decode an answer like pyvisa's read_binary_values: an IEEE 488.2 block (#<n><length><data>) or plain bytes."""
    import numpy as np  # noqa: PLC0415

    if data.startswith(b"#"):
        digits = int(data[1:2])
        length = int(data[2 : 2 + digits])
        data = data[2 + digits : 2 + digits + length]
    dtype = np.dtype(datatype).newbyteorder(">" if is_big_endian else "<")
    array = np.frombuffer(data[: len(data) // dtype.itemsize * dtype.itemsize], dtype=dtype)
    if container in (np.array, np.ndarray):
        return array.copy()
    return container(array.tolist())


def ascii_values(
    text: str,
    converter: str = "f",
    separator: str = ",",
    container: Callable[..., object] = list,
) -> Any:  # noqa: ANN401
    """Decode an answer like pyvisa's read_ascii_values."""
    import numpy as np  # noqa: PLC0415

    cast = int if converter in ("d", "i") else float
    values = [cast(v) for v in text.strip().split(separator) if v.strip()]
    if container in (np.array, np.ndarray):
        return np.array(values)
    return container(values)


def call_text(name: str, args: tuple = (), kwargs: dict | None = None) -> str:
    """Write a call like name(1, 'a', timeout=2)."""
    parts = [repr(a) for a in args] + [f"{k}={v!r}" for k, v in sorted((kwargs or {}).items())]
    return f"{name}({', '.join(parts)})"


def given_arguments(function: Any, args: tuple, kwargs: dict) -> dict[str, Any]:  # noqa: ANN401
    """Return the arguments of a call by name, without those equal to the default, so spelling does not matter."""
    signature = inspect.signature(function)
    bound = signature.bind(None, *args, **kwargs)  # None for self
    arguments = dict(list(bound.arguments.items())[1:])
    extra = arguments.pop("kwargs", {})
    defaults = {name: p.default for name, p in signature.parameters.items()}
    return {k: v for k, v in arguments.items() if defaults.get(k) != v} | extra


# --- pysweepme ports --------------------------------------------------------------------------------------------


class FakePortMixin:
    """Replaces the *_internal hooks of pysweepme's Port, so the public write/read rules of Port stay in effect."""

    channel: Channel

    def open_internal(self) -> None:
        """Nothing to open."""

    def close_internal(self) -> None:
        """Nothing to close."""

    def clear_internal(self) -> None:
        """Clearing drops an unanswered query and unread bytes, like a device clear."""
        self.channel.clear()

    def write_internal(self, cmd: str | bytes) -> None:
        """Record a text command; bytes are recorded as bytes with the terminator, as the COM port sends them."""
        if isinstance(cmd, (bytes, bytearray)):
            properties = self.port_properties
            eol = properties.get("EOLwrite") or properties.get("EOL") or ""
            self.channel.write_bytes(bytes(cmd) + eol.encode(properties.get("encoding") or "latin-1"))
        else:
            self.channel.write_text(cmd)

    def write_raw_internal(self, cmd: bytes) -> None:
        """Record bytes."""
        self.channel.write_bytes(cmd)

    def read_internal(self, digits: int = 0) -> str:
        """Read the rest of the answer as text."""
        return self.channel.read_text()

    def get_identification(self) -> str:
        """Query *IDN? like pysweepme's instrument ports; a COM port's identification describes the port, no I/O."""
        if type(self).__name__.removesuffix("port") in IDN_PORT_TYPES:
            self.write("*IDN?")
            return self.read()
        return "not available"

    def read_raw_internal(self) -> bytes:
        """Read the rest of the answer as bytes."""
        return self.channel.read_bytes()

    def read_bytes_internal(self, count: int, *, break_on_termchar: bool) -> bytes:
        """Read count bytes of the answer; missing bytes are zeros."""
        return self.channel.read_bytes(count, pad=True)


class RawHandle:
    """Stands in for the pyserial or pyvisa object at port.port, for drivers that bypass the port's methods.

    Its reads answer like the port; setting an attribute (e.g. read_termination) is recorded as a port property.
    """

    def __init__(self, channel: Channel) -> None:
        object.__setattr__(self, "_channel", channel)

    def __setattr__(self, name: str, value: Any) -> None:  # noqa: ANN401
        TRACE.add("P", f"port.{name}={value!r}")
        object.__setattr__(self, name, value)

    @property
    def channel(self) -> Channel:
        """The channel of the port."""
        return object.__getattribute__(self, "_channel")

    def write(self, data: str | bytes) -> int:
        """Write text (pyvisa) or bytes (pyserial)."""
        if isinstance(data, str):
            self.channel.write_text(data)
        else:
            self.channel.write_bytes(bytes(data))
        return len(data)

    def write_raw(self, data: bytes) -> int:
        """Write bytes like pyvisa."""
        self.channel.write_bytes(bytes(data))
        return len(data)

    def query(self, cmd: str) -> str:
        """Write and read like pyvisa."""
        self.channel.write_text(cmd)
        return self.channel.read_text()

    def read_binary_values(
        self,
        datatype: str = "f",
        is_big_endian: bool = False,
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Read an IEEE block like pyvisa."""
        return binary_values(self.channel.read_bytes(), datatype, is_big_endian, container)

    def query_binary_values(
        self,
        message: str,
        datatype: str = "f",
        is_big_endian: bool = False,
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Write and read an IEEE block like pyvisa."""
        self.channel.write_text(message)
        return self.read_binary_values(datatype, is_big_endian, container)

    def read_ascii_values(
        self,
        converter: str = "f",
        separator: str = ",",
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Read comma separated values like pyvisa."""
        return ascii_values(self.channel.read_text(), converter, separator, container)

    def query_ascii_values(
        self,
        message: str,
        converter: str = "f",
        separator: str = ",",
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Write and read comma separated values like pyvisa."""
        self.channel.write_text(message)
        return self.read_ascii_values(converter, separator, container)

    def read(self, size: int = 0) -> bytes:
        """Read like pyserial: size bytes, or the whole answer for size 0."""
        return self.channel.read_bytes(size or None)

    def read_raw(self, size: int | None = None) -> bytes:
        """Read one answer as bytes like pyvisa."""
        return self.channel.read_bytes()

    def readline(self) -> bytes:
        """Read up to the next line break."""
        data = self.channel.take_line()
        TRACE.add("RB", repr(data))
        return data

    def control_ren(self, mode: int) -> None:
        """Set the remote enable line like pyvisa (e.g. go to local); recorded as a call."""
        TRACE.add("C", f"port.control_ren({int(mode)})")

    def read_stb(self) -> int:
        """Serial poll like pyvisa: the case's status byte (default 1, bit 0 'command complete' on many instruments)."""
        TRACE.add("C", "port.read_stb()")
        return self.channel.responder.status_byte

    def reset_input_buffer(self) -> None:
        """Drop an unanswered command."""
        self.channel.clear()

    reset_output_buffer = flush = flushInput = flushOutput = clear = reset_input_buffer  # noqa: N815

    @property
    def in_waiting(self) -> int:
        """Bytes waiting."""
        return self.channel.waiting()

    def inWaiting(self) -> int:  # noqa: N802 - pyserial 2 name
        """Bytes waiting."""
        return self.channel.waiting()


FAKE_PORT_CLASSES: dict[str, type] = {}


def fake_port_class(port_type: str) -> type:
    """Return a fake port class for a port type; its name ends in 'port' so that Port derives the type from it."""
    from pysweepme import Ports  # noqa: PLC0415 - pysweepme is loaded by the tracer

    if port_type not in FAKE_PORT_CLASSES:
        members = {"in_waiting": com_in_waiting} if port_type == "COM" else {}  # only pysweepme's COM port has it
        FAKE_PORT_CLASSES[port_type] = type(f"{port_type}port", (FakePortMixin, Ports.Port), members)
    return FAKE_PORT_CLASSES[port_type]


def com_in_waiting(self: Any) -> int:  # noqa: ANN401
    """Bytes waiting, like pysweepme's COMport.in_waiting()."""
    return self.port.in_waiting


def port_type_of(resource: str) -> str:
    """Return the pysweepme port type of a resource string, as Ports.get_port decides it."""
    from pysweepme import Ports  # noqa: PLC0415

    for prefix in ("GPIB", "PXI", "ASRL", "TCPIP", "COM", "SOCKET"):
        if resource.startswith(prefix):
            return prefix
    if resource.startswith("USB"):
        return "USBTMC"
    if Ports.is_IP(resource)[0]:
        return "SOCKET"
    msg = f"unknown port type of {resource!r}"
    raise ValueError(msg)


def install_fake_ports(responder: Responder) -> None:
    """Make pysweepme hand out fake ports, so every driver gets one wherever it asks for a port."""
    from pysweepme import Ports  # noqa: PLC0415

    def get_port(resource: str, properties: dict | None = None) -> Ports.Port:
        port = fake_port_class(port_type_of(resource))(resource)
        port.channel = Channel(responder)
        port.port = RawHandle(port.channel)
        defaults = dict(port.port_properties)
        if properties:
            port.port_properties.update(properties)
            for key, value in sorted(properties.items()):
                if key not in VOLATILE_PORT_PROPERTIES and defaults.get(key) != value:
                    TRACE.add("P", f"{key}={value!r}")
        port.open()
        if port.port_properties.get("clear"):
            port.clear()
        return port

    Ports.get_port = get_port


# --- connections a driver opens itself --------------------------------------------------------------------------


class Recording:
    """Base of the fake transports: attributes set after construction are recorded as P, unknown methods as C."""

    _name = "transport"

    def __init__(self, channel: Channel) -> None:
        object.__setattr__(self, "channel", channel)

    def __setattr__(self, name: str, value: Any) -> None:  # noqa: ANN401
        TRACE.add("P", f"{self._name}.{name}={value!r}")
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401 - only called for names the fake does not define
        if name.startswith("__"):
            raise AttributeError(name)

        def method(*args: Any, **kwargs: Any) -> None:  # noqa: ANN401
            TRACE.add("C", call_text(f"{self._name}.{name}", args, kwargs))

        return method

    def __enter__(self) -> Recording:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        """Record closing the connection."""
        TRACE.add("C", f"{self._name}.close()")


class FakeSerial(Recording):
    """Stands in for serial.Serial."""

    _name = "serial"

    def __init__(
        self,
        port: str | None = None,
        baudrate: int = 9600,
        bytesize: int = 8,
        parity: str = "N",
        stopbits: float = 1,
        timeout: float | None = None,
        xonxoff: bool = False,
        rtscts: bool = False,
        write_timeout: float | None = None,
        dsrdtr: bool = False,
        inter_byte_timeout: float | None = None,
        exclusive: bool | None = None,
        **kwargs: Any,  # noqa: ANN401
    ) -> None:
        super().__init__(Channel(RESPONDER[0], raw=True))
        arguments = given_arguments(FakeSerial.__init__, (), locals_of(locals()))
        TRACE.add("P", call_text("serial.Serial", (), arguments))
        object.__setattr__(self, "is_open", port is not None)

    def open(self) -> None:
        """Record opening the port."""
        TRACE.add("C", "serial.open()")
        object.__setattr__(self, "is_open", True)

    def close(self) -> None:
        """Record closing the port."""
        TRACE.add("C", "serial.close()")
        object.__setattr__(self, "is_open", False)

    def isOpen(self) -> bool:  # noqa: N802 - pyserial 2 name
        """Whether the port is open."""
        return self.is_open

    def write(self, data: bytes) -> int:
        """Write bytes."""
        self.channel.write_bytes(bytes(data))
        return len(data)

    def read(self, size: int = 1) -> bytes:
        """Read size bytes of the answer, fewer if it is shorter (a timeout of pyserial)."""
        return self.channel.read_bytes(size)

    def read_all(self) -> bytes:
        """Read the rest of the answer."""
        return self.channel.read_bytes()

    def readline(self, size: int = -1) -> bytes:
        """Read up to the next line break."""
        data = self.channel.take_line()
        TRACE.add("RB", repr(data))
        return data

    def read_until(self, expected: bytes = b"\n", size: int | None = None) -> bytes:
        """Read up to the expected bytes."""
        data = self.channel.take_line(expected)
        TRACE.add("RB", repr(data))
        return data

    def readlines(self) -> list[bytes]:
        """Read the rest of the answer as lines."""
        return self.channel.read_bytes().splitlines(keepends=True)

    @property
    def in_waiting(self) -> int:
        """Bytes waiting."""
        return self.channel.waiting()

    def inWaiting(self) -> int:  # noqa: N802 - pyserial 2 name
        """Bytes waiting."""
        return self.channel.waiting()

    def reset_input_buffer(self) -> None:
        """Drop unread bytes."""
        self.channel.clear()

    flushInput = reset_input_buffer  # noqa: N815

    def reset_output_buffer(self) -> None:
        """Nothing is buffered."""

    flushOutput = flush = reset_output_buffer  # noqa: N815


def locals_of(values: dict[str, Any]) -> dict[str, Any]:
    """Return the arguments of FakeSerial.__init__ from its locals()."""
    arguments = {k: v for k, v in values.items() if k not in ("self", "__class__", "kwargs")}
    return arguments | values.get("kwargs", {})


class FakeSocket(Recording):
    """Stands in for socket.socket.

    Recording starts with connect (or sendto): libraries probe sockets when they are imported (urllib3 binds '::1' to
    see whether IPv6 works), which says nothing about the driver.
    """

    _name = "socket"

    def __init__(
        self,
        family: int = -1,
        type: int = -1,  # noqa: A002 - socket.socket's own argument name
        proto: int = -1,
        fileno: int | None = None,
    ) -> None:
        super().__init__(Channel(RESPONDER[0], raw=True))
        kind = {(-1, -1): "", (2, 1): "", (2, 2): "UDP"}.get((int(family), int(type)), f"{family}, {type}")
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "connected", False)

    def __setattr__(self, name: str, value: Any) -> None:  # noqa: ANN401
        if self.connected:
            TRACE.add("P", f"socket.{name}={value!r}")
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401 - only called for names the fake does not define
        if name.startswith("__"):
            raise AttributeError(name)

        def method(*args: Any, **kwargs: Any) -> None:  # noqa: ANN401
            if object.__getattribute__(self, "connected"):
                TRACE.add("C", call_text(f"socket.{name}", args, kwargs))

        return method

    def close(self) -> None:
        """Record closing the connection, if it was connected."""
        if self.connected:
            TRACE.add("C", "socket.close()")

    def connect(self, address: Any) -> None:  # noqa: ANN401
        """Record where the driver connects to."""
        object.__setattr__(self, "connected", True)
        TRACE.add("P", f"socket({self.kind}).connect({address!r})")

    def connect_ex(self, address: Any) -> int:  # noqa: ANN401
        """Record where the driver connects to; success."""
        self.connect(address)
        return 0

    def settimeout(self, value: float | None) -> None:
        """Record the timeout."""
        TRACE.add("P", f"socket.settimeout({value!r})")

    def gettimeout(self) -> float | None:
        """No timeout."""
        return None

    def send(self, data: bytes) -> int:
        """Send bytes."""
        self.channel.write_bytes(bytes(data))
        return len(data)

    def sendall(self, data: bytes) -> None:
        """Send bytes."""
        self.channel.write_bytes(bytes(data))

    def sendto(self, data: bytes, address: Any) -> int:  # noqa: ANN401
        """Send bytes to an address (UDP)."""
        object.__setattr__(self, "connected", True)
        TRACE.add("P", f"socket({self.kind}).sendto({address!r})")
        return self.send(data)

    def recv(self, bufsize: int, flags: int = 0) -> bytes:
        """Receive up to bufsize bytes of the answer."""
        return self.channel.read_bytes(bufsize)

    def recvfrom(self, bufsize: int, flags: int = 0) -> tuple[bytes, tuple[str, int]]:
        """Receive up to bufsize bytes of the answer (UDP)."""
        return self.recv(bufsize), ("0.0.0.0", 0)  # noqa: S104 - no address is bound

    def fileno(self) -> int:
        """No file descriptor."""
        return -1


def create_connection(address: Any, timeout: Any = None, *args: Any, **kwargs: Any) -> FakeSocket:  # noqa: ANN401
    """Stands in for socket.create_connection."""
    sock = FakeSocket()
    sock.connect(address)
    if timeout is not None:
        sock.settimeout(timeout)
    return sock


class FakeVisaResource(Recording):
    """Stands in for a pyvisa resource opened with ResourceManager().open_resource()."""

    _name = "visa"

    def __init__(self, name: str, **kwargs: Any) -> None:  # noqa: ANN401
        super().__init__(Channel(RESPONDER[0]))
        object.__setattr__(self, "resource_name", name)
        TRACE.add("P", call_text("visa.open_resource", (name,), kwargs))

    def write(self, message: str, termination: str | None = None, encoding: str | None = None) -> int:
        """Write text."""
        self.channel.write_text(message)
        return len(message)

    def write_raw(self, message: bytes) -> int:
        """Write bytes."""
        self.channel.write_bytes(bytes(message))
        return len(message)

    def read(self, termination: str | None = None, encoding: str | None = None) -> str:
        """Read the answer as text."""
        return self.channel.read_text().rstrip("\r\n")

    def read_raw(self, size: int | None = None) -> bytes:
        """Read the answer as bytes."""
        return self.channel.read_bytes()

    def read_bytes(self, count: int, chunk_size: int | None = None, break_on_termchar: bool = False) -> bytes:
        """Read count bytes."""
        return self.channel.read_bytes(count, pad=True)

    def query(self, message: str, delay: float | None = None) -> str:
        """Write and read."""
        self.write(message)
        return self.read()

    def query_ascii_values(
        self,
        message: str,
        converter: str = "f",
        separator: str = ",",
        container: Callable[..., object] = list,
        delay: float | None = None,
    ) -> Any:  # noqa: ANN401
        """Write and read comma separated values."""
        return ascii_values(self.query(message), converter, separator, container)

    def read_ascii_values(
        self,
        converter: str = "f",
        separator: str = ",",
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Read comma separated values."""
        return ascii_values(self.read(), converter, separator, container)

    def read_binary_values(
        self,
        datatype: str = "f",
        is_big_endian: bool = False,
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Read an IEEE block."""
        return binary_values(self.channel.read_bytes(), datatype, is_big_endian, container)

    def query_binary_values(
        self,
        message: str,
        datatype: str = "f",
        is_big_endian: bool = False,
        container: Callable[..., object] = list,
        **kwargs: object,
    ) -> Any:  # noqa: ANN401
        """Write and read an IEEE block."""
        self.channel.write_text(message)
        return self.read_binary_values(datatype, is_big_endian, container)

    def clear(self) -> None:
        """Device clear."""
        TRACE.add("C", "visa.clear()")
        self.channel.clear()


class FakeResourceManager(Recording):
    """Stands in for pyvisa.ResourceManager."""

    _name = "visa"

    def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: ANN401
        super().__init__(Channel(RESPONDER[0]))

    def list_resources(self, query: str = "?*::INSTR") -> tuple[str, ...]:
        """The case's port is the only resource."""
        return (RESOURCE[0],) if RESOURCE[0] else ()

    def open_resource(self, name: str, **kwargs: Any) -> FakeVisaResource:  # noqa: ANN401
        """Open a fake resource."""
        return FakeVisaResource(name, **kwargs)


class FakeResponse:
    """Stands in for a requests.Response."""

    def __init__(self, content: bytes) -> None:
        self.content = content
        self.text = content.decode("utf-8", "replace")
        self.status_code = 200
        self.ok = True
        self.headers: dict[str, str] = {}

    def json(self, **kwargs: Any) -> Any:  # noqa: ANN401
        """Parse the answer as JSON."""
        import json  # noqa: PLC0415

        return json.loads(self.text)

    def raise_for_status(self) -> None:
        """Always 200."""


def fake_request(method: str) -> Any:  # noqa: ANN401
    """Return a function standing in for requests.get, post, ...; the answer is the responder's answer to the URL."""

    def request(url: str, *args: Any, **kwargs: Any) -> FakeResponse:  # noqa: ANN401
        kwargs.pop("timeout", None)
        TRACE.add("C", call_text(f"requests.{method}", (url, *args), kwargs))
        answer = RESPONDER[0].answer(url)
        content = answer.encode("utf-8") if isinstance(answer, str) else bytes(answer)
        TRACE.add("R", content.decode("latin-1"))
        return FakeResponse(content)

    return request


RESPONDER: list[Responder] = []
RESOURCE: list[str] = [""]


def install_transports(responder: Responder, resource: str) -> None:
    """Replace serial.Serial, socket.socket, pyvisa.ResourceManager and requests by fakes, where installed."""
    import socket  # noqa: PLC0415

    RESPONDER[:] = [responder]
    RESOURCE[0] = resource
    real_socket = socket.socket
    real_socketpair = socket.socketpair

    def socketpair(*args: Any, **kwargs: Any) -> tuple[Any, Any]:  # noqa: ANN401
        """Real sockets for socketpair, which asyncio needs for its event loop."""
        socket.socket = real_socket
        try:
            return real_socketpair(*args, **kwargs)
        finally:
            socket.socket = FakeSocket

    socket.socket = FakeSocket
    socket.socketpair = socketpair
    socket.create_connection = create_connection
    try:
        import serial  # noqa: PLC0415

        serial.Serial = FakeSerial
    except ImportError:
        pass
    try:
        import pyvisa  # noqa: PLC0415

        pyvisa.ResourceManager = FakeResourceManager
    except ImportError:
        pass
    try:
        import requests  # noqa: PLC0415

        for method in ("get", "post", "put", "delete", "patch", "head"):
            setattr(requests, method, fake_request(method))
    except ImportError:
        pass
