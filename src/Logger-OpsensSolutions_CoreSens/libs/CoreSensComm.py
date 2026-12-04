"""UDP communication with Opsens Solutions CoreSens systems: command and data packages, and the shared connection."""

from __future__ import annotations

import io
import select
import socket
import struct

from pysweepme.ErrorMessage import debug


class CommandPackage:
    """A text command or response as sent over the command port."""

    headerFmt = "<HH"

    def __init__(self, command: str | None = None) -> None:
        """Create a package holding the given command."""
        self.command = command

    @classmethod
    def fromBytes(cls, bytesToConvert: bytes) -> CommandPackage | bool:  # noqa: N802, N803
        """Decode a received command package, or return False if it is malformed."""
        length = len(bytesToConvert)
        # header is 4 bytes, data must be null-terminated, so at least 5 bytes required
        if length < 5:  # noqa: PLR2004
            debug("CoreSens: Command bytes too short")
            return False
        commandPackage = CommandPackage()  # noqa: N806
        byteStream = io.BytesIO(bytesToConvert)  # noqa: N806
        dataType, size = struct.unpack(cls.headerFmt, byteStream.read(4))  # noqa: N806
        if dataType != 300:  # noqa: PLR2004
            debug("CoreSens: Wrong Data Type.")
            return False
        if size + 4 != length:
            debug("CoreSens: Data length does not match expected size")
            return False
        data = byteStream.read()
        if data[-1] != 0:
            debug("CoreSens: Data was not null-terminated.")
            return False
        commandPackage.command = data.strip(b"\r\n\x00").decode()
        return commandPackage

    def toBytes(self) -> bytes:  # noqa: N802
        """Encode the command with header, CR LF and the terminating null byte."""
        byteStream = io.BytesIO()  # noqa: N806
        byteStream.write(struct.pack(self.headerFmt, 300, len(self.command) + 3))
        byteStream.write(self.command.encode() + b"\r\n\x00")
        return byteStream.getvalue()


class DataPackage:
    """A package of measurement points of one channel as sent over the data port."""

    headerFmt = "<BBBBI"
    dataFmt = "<Qf"

    def __init__(self) -> None:
        """Create an empty package."""
        self.SystemID = None
        self.ModuleID = None
        self.ChannelID = None
        self.DataType = None
        self.MeasureQuantity = None
        self.Data = None

    @classmethod
    def fromBytes(cls, bytesToConvert: bytes) -> DataPackage | bool:  # noqa: N802, N803
        """Decode a received data package, or return False if it is malformed."""
        length = len(bytesToConvert)
        # even for zero data poins, header must be 8 bytes at least
        if length < 8:  # noqa: PLR2004
            debug("CoreSens: Package too short")
            return False
        dataPackage = DataPackage()  # noqa: N806
        # as the number of data points is dynamic, we use a bytestream, so that we can
        # loop over the number of data points and just continue reading from the stream
        byteStream = io.BytesIO(bytesToConvert)  # noqa: N806
        (
            dataPackage.SystemID,
            dataPackage.ModuleID,
            dataPackage.ChannelID,
            dataPackage.DataType,
            dataPackage.MeasureQuantity,
        ) = struct.unpack(cls.headerFmt, byteStream.read(8))
        # The device sends further charaters (\x00)
        # after the actual data, so the UDP package might be larger than the measurement points
        if length < 8 + 12 * dataPackage.MeasureQuantity:
            debug("CoreSens: Package length does not match to MeasureQuantity")
            return False
        dataPackage.Data = []
        for _i in range(dataPackage.MeasureQuantity):
            MeasurementPoint = struct.unpack(cls.dataFmt, byteStream.read(12))  # noqa: N806
            dataPackage.Data.append(MeasurementPoint)
        return dataPackage

    def toBytes(self) -> bytes:  # noqa: N802
        """Encode the package."""
        byteStream = io.BytesIO()  # noqa: N806
        byteStream.write(
            struct.pack(
                self.headerFmt,
                self.SystemID,
                self.ModuleID,
                self.ChannelID,
                self.DataType,
                self.MeasureQuantity,
            ),
        )
        for dataPoint in self.Data:  # noqa: N806
            byteStream.write(struct.pack(self.dataFmt, *dataPoint))
        return byteStream.getvalue()

    @staticmethod
    def fromData(  # noqa: N802
        SystemID: int,  # noqa: N803
        ModuleID: int,  # noqa: N803
        ChannelID: int,  # noqa: N803
        DataType: int,  # noqa: N803
        Data: list[tuple[int, float]],  # noqa: N803
    ) -> DataPackage:
        """Create a package from the given measurement points."""
        dataPackage = DataPackage()  # noqa: N806
        dataPackage.SystemID = SystemID
        dataPackage.ModuleID = ModuleID
        dataPackage.ChannelID = ChannelID
        dataPackage.DataType = DataType
        dataPackage.MeasureQuantity = len(Data)
        dataPackage.Data = Data
        return dataPackage


dummyData = [
    (1234, 23.5),
    (1235, 25.5),
    (1236, 22.5),
    (1237, -19.3),
]


def getDummyPackage(dummyTime: int) -> bytes:  # noqa: N802, N803
    """Return an encoded data package with dummy values, for tests."""
    taggedDummyData = [(dummyTime, 5.5), *dummyData]  # noqa: N806
    package = DataPackage.fromData(50, 13, 1, 2, taggedDummyData)
    return package.toBytes()


class UDPconnection:
    """Singleton class to handle the UDP communication."""

    _instance = None

    def __init__(self, IP_server: str, IP_local: str) -> None:  # noqa: N803
        """Open the sockets on the first call; later calls return the same connection unchanged."""
        # this ensures that this class can be called multiple times without performing __init__ every time
        if not hasattr(self, "_is_init_complete"):
            self._is_init_complete = True

            self.UDPDataSocket = None  # Data communication socket
            self.UDPCommandSenderSocket = None  # Command communication socket for sending commands
            self.UDPCommandReceiverSocket = None  # Command communication socket for receiving responses to commands

            self.data = None
            self._data_dict = {}

            self.maxPacketSize = 1024
            self.maxBufferSize = 4 * 1024 * 1024  # 4 MB buffer

            self.packagesRead = 0  # can be removed later

            self.serverAddressPort = (IP_server, 50910)

            self._verbose_mode = False

            try:
                if not (
                    all(x.isdigit() for x in IP_server.split(".")) and len(IP_server.split(".")) == 4
                ):  # noqa: PLR2004
                    msg = f"Server IP address '{IP_server}' has incorrect format."
                    raise ValueError(msg)

                if not (
                    all(x.isdigit() for x in IP_local.split(".")) and len(IP_local.split(".")) == 4
                ):  # noqa: PLR2004
                    msg = f"Local IP address '{IP_local}' has incorrect format."
                    raise ValueError(msg)

                self.UDPDataSocket = self.connectReceiver(addressPort=(IP_local, 50911), multicast=True)
                self.UDPCommandReceiverSocket = self.connectReceiver(addressPort=(IP_local, 50910))
                self.UDPCommandSenderSocket = socket.socket(family=socket.AF_INET, type=socket.SOCK_DGRAM)
            except BaseException:
                # close what was opened and drop the instance, so that the next call starts from scratch
                self.close()
                raise

    def __new__(cls, *args: object, **kwargs: object) -> UDPconnection:  # noqa: ARG004
        """Return the one instance of the class, creating it on the first call."""
        # this ensures that the class can be called multiple times without creating a new instance
        if not isinstance(cls._instance, cls):
            cls._instance = object.__new__(cls)

        return cls._instance

    @staticmethod
    def getIPSuggestions(targetIP: str = "10.255.255.255") -> tuple[str, list[str]]:  # noqa: N802, N803
        """Return the likely local IP address and the other addresses of this computer."""
        try:
            IP1 = socket.gethostbyname_ex(socket.gethostname())[-1]  # noqa: N806
            IP2 = socket.gethostbyname_ex(socket.gethostname())[-1]  # noqa: N806
            alternatives = IP1 + IP2
        except OSError:
            alternatives = []
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((targetIP, 1))
            likelyIP = s.getsockname()[0]  # noqa: N806
        except OSError:
            likelyIP = ""  # noqa: N806
        return likelyIP, list(set(alternatives))

    def connectReceiver(
        self, addressPort: tuple[str, int], multicast: bool = False
    ) -> socket.socket:  # noqa: N802, N803, FBT001, FBT002
        """Open a receiving socket on the given local address and port."""
        receiver = socket.socket(
            family=socket.AF_INET,
            type=socket.SOCK_DGRAM,
            proto=socket.IPPROTO_UDP if multicast else 0,
        )
        receiver.bind(addressPort)
        receiver.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # multiple applications on the same PC
        receiver.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self.maxBufferSize)  # Buffer size is set here
        buffer_size = receiver.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
        if buffer_size < self.maxBufferSize:
            msg = "Unable to increase buffer size for UDP communication"
            raise OSError(msg)
        if multicast:
            mreq = struct.pack("4s4s", socket.inet_aton("239.0.0.1"), socket.inet_aton(addressPort[0]))
            receiver.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        return receiver

    def close(self) -> None:
        """Close all sockets and drop the instance, so that the next call of the class opens new sockets."""
        if type(self)._instance is self:
            type(self)._instance = None

        if self.UDPDataSocket is not None:
            self.UDPDataSocket.close()
            self.UDPDataSocket = None

        if self.UDPCommandSenderSocket is not None:
            self.UDPCommandSenderSocket.close()
            self.UDPCommandSenderSocket = None

        if self.UDPCommandReceiverSocket is not None:
            self.UDPCommandReceiverSocket.close()
            self.UDPCommandReceiverSocket = None

    def query(self, cmd: str, multi_package: bool = False) -> list[str]:  # noqa: FBT001, FBT002
        """Send a command and return a list of strings containing the information of the returned packages.

        Args:
            cmd: command to be send being a string
            multi_package: if True packages from multiple channels are readout using a timeout
        """
        self._last_cmd = cmd
        self.UDPCommandSenderSocket.sendto(CommandPackage(cmd).toBytes(), self.serverAddressPort)
        if self._verbose_mode:
            debug(f"CoreSens: Send command -> {cmd}")

        packages = []  # this list will be used to collect all packages

        # We immediately check whether the command is returned
        # The first two packages are read with a timeout > 0.0 s
        if self.is_package_ready(self.UDPCommandReceiverSocket, 5.0):
            package = self.read_single_package(self.UDPCommandReceiverSocket)[:-3].decode()
            if self._verbose_mode:
                debug(f"CoreSens: Receive command <- {package}")
        else:
            msg = (
                "Timeout after sending command to CoreSens device. Please check whether the correct IP address is "
                "used or whether a firewall stops communication."
            )
            raise TimeoutError(msg)

        if self.is_package_ready(self.UDPCommandReceiverSocket, 5.0):
            package = self.read_single_package(self.UDPCommandReceiverSocket)[:-4].decode()
            packages.append(package)
            if self._verbose_mode:
                debug(f"CoreSens: Receive response <- {package}")
        else:
            msg = (
                "Timeout after sending command to CoreSens device. Please check whether the correct IP address is "
                "used or whether a firewall stops communication."
            )
            raise TimeoutError(msg)

        if package.startswith("Err"):
            self._report_error(package)

        if multi_package:
            # reading out all remaining packages
            while self.is_package_ready(self.UDPCommandReceiverSocket, 0.3):
                package = self.read_single_package(self.UDPCommandReceiverSocket)[:-3].decode()
                if self._verbose_mode:
                    debug(f"CoreSens: Receive command <- {package}")

                if self.is_package_ready(self.UDPCommandReceiverSocket, 0.3):
                    package = self.read_single_package(self.UDPCommandReceiverSocket)[:-4].decode()
                    packages.append(package)
                    if self._verbose_mode:
                        debug(f"CoreSens: Receive response <- {package}")

                if package.startswith("Err"):
                    self._report_error(package)

        # we return a list of all received packages excludind packages that just return the command
        return packages

    @staticmethod
    def _report_error(package: str) -> None:
        """Write the meaning of a response starting with 'Err' to the debug log."""
        error_code = int(package[3:-1].strip())

        if error_code in error_codes:
            debug(f"CoreSens: {error_codes[error_code]}")
        else:
            debug(f"CoreSens: Error code not defined -> {package}")

    def is_package_ready(self, receiver: socket.socket, timeout: float = 0.0) -> bool:
        """Return whether a package can be read from the socket within the timeout."""
        ready, _, _ = select.select([receiver], [], [], timeout)
        return bool(ready)

    def read_single_package(self, receiver: socket.socket) -> bytes:
        """Return the next package of the socket."""
        return receiver.recvfrom(self.maxPacketSize)[0]

    def read_all_packages(self, receiver: socket.socket) -> list[bytes]:
        """Return all packages that are waiting at the socket."""
        data = []
        while self.is_package_ready(receiver):
            data += [self.read_single_package(receiver)]

        return data

    def read_data(self) -> None:
        """Read out the buffer once and split the data regarding all channels."""
        while self.is_package_ready(self.UDPDataSocket):
            package = self.read_single_package(self.UDPDataSocket)

            dp = DataPackage.fromBytes(package)

            if dp.SystemID not in self._data_dict:
                self._data_dict[dp.SystemID] = {}
            if dp.ModuleID not in self._data_dict[dp.SystemID]:
                self._data_dict[dp.SystemID][dp.ModuleID] = {}
            if dp.ChannelID not in self._data_dict[dp.SystemID][dp.ModuleID]:
                self._data_dict[dp.SystemID][dp.ModuleID][dp.ChannelID] = {"time": [], "value": []}

            time_vals, measure_vals = list(zip(*dp.Data, strict=True))
            # translates integer into seconds since 01.01.1970
            self._data_dict[dp.SystemID][dp.ModuleID][dp.ChannelID]["time"] += [x / 10000 for x in time_vals]
            self._data_dict[dp.SystemID][dp.ModuleID][dp.ChannelID]["value"] += measure_vals

            self.packagesRead += 1

    def get_data(self, system: int = 1, slot: int = 1, channel: int = 1) -> tuple[list[float], list[float]]:
        """Return two lists: time and value data series."""
        if system not in self._data_dict:
            debug(f"UDPcomm: No data for system {system!r}")
            return [], []
        if slot not in self._data_dict[system]:
            debug(f"UDPcomm: No data for slot {system!r} {slot!r}")
            return [], []
        if channel not in self._data_dict[system][slot]:
            debug(f"UDPcomm: No data for channel {system!r} {slot!r} {channel!r}")
            return [], []

        time_vals = self._data_dict[system][slot][channel]["time"]
        measure_vals = self._data_dict[system][slot][channel]["value"]

        self._data_dict[system][slot][channel]["time"] = []
        self._data_dict[system][slot][channel]["value"] = []

        return time_vals, measure_vals


error_codes = {
    0: "No error",
    -104: "Invalid parameter(s) value",
    -105: "Too many numeric suffixes",
    -110: "No input command to parse",
    -114: "Numeric suffix is invalid",
    -116: "Invalid value in numeric or channel list (out of range)",
    -117: "Invalid number of dimensions in a channel list",
    -120: "Parameter of type numeric value overflowed its storage",
    -130: "Wrong units for parameter",
    -140: "Wrong type of parameters",
    -150: "Wrong number of parameters",
    -160: "Unmatched quotation mark (single/double) in parameter",
    -165: "Unmatched bracket",
    -170: "Invalid SCPI command (Command keywords were not recognize)",
    -180: "No entry in list to retrieve",
    -190: "Too many dimensions in entry to be returned in parameters",
    -201: "Acquisition in progress",
    -202: "File acquisition in progress",
    -203: "Module upgrade in progress",
    -204: "Unknown format.",
    -207: "No client connected to receive the data",
    -301: "Sensor list is full",
    -302: "Sensor name is invalid, it must be between 00 and 99 with 2 digits",
    -303: "Sensor name already in use",
    -304: "Sensor type invalid on board",
    -311: "System number is invalid",
    -331: "Channel number is invalid",
    -332: "Sensor number is invalid",
    -333: "Sensor not assigned to a channel",
    -334: "All channel are disabled, can't start an acquisition",
    -335: "Filter type is invalid",
    -450: "Error while trying to get the current value",
    -451: "Error while setting the current value of the current source",
    -501: "Error, firmware upgrade file is invalid or corrupted",
    -505: "Generic error occurs when upgrading modules or firmware",
}


if __name__ == "__main__":
    senderPackage = DataPackage.fromData(50, 13, 1, 2, dummyData)
    encoded = senderPackage.toBytes()
    debug(f"Encoded: {encoded}")

    receiverPackage = DataPackage.fromBytes(encoded)

    debug(f"Decoded: {vars(receiverPackage)}")
