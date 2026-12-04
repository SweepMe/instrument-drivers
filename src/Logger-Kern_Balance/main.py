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
#
# SweepMe! driver
# * Module: Logger
# * Instrument: Kern Balance

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pysweepme.commands import Unit, command
from pysweepme.EmptyDeviceClass import EmptyDevice

Grams = Annotated[float, Unit("g")]
WeightUnit = Literal["g", "kg"]

WEIGHT_UNITS = ("g", "kg")

# time unit of the flow -> factor from the flow per second
TIME_FACTORS: dict[str, float] = {"s": 1.0, "min": 60.0, "h": 3600.0}

# KCP: Kern Communication Protocol; tws: older protocol with the commands t, w and s only
KCP = "KCP"
TWS = "tws"


class Device(EmptyDevice):
    """Driver for Kern balances, scales and terminals with the KCP protocol or the older tws protocol."""

    actions = ["tare", "zero"]  # noqa: RUF012 - read by SweepMe!'s ActionManager

    def __init__(self) -> None:
        """Define the returned variables and the port."""
        super().__init__()

        self.shortname = "Kern Balance"

        self.variables = ["Weight", "Stable", "Overload"]
        self.units = ["g", "", ""]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        self.port_manager = True
        self.port_types = ["COM", "SOCKET"]
        self.port_properties = {
            "baudrate": 9600,
            "EOL": "\r\n",  # terminator is CR/LF
            "parity": "N",
            "timeout": 0.1,  # short timeout for quick protocol check in 'connect' method
            "SOCKET_EOLwrite": "\r\n",
            "SOCKET_EOLread": "\r\n",
        }

        # GUI values as entered; configure converts them
        self.weight_unit: str = "g"
        self.read_stabilized_setting: Any = False
        self.initial_tare_setting: Any = False
        self.initial_zero_setting: Any = False
        self.flow_calculation_setting: Any = False
        self.time_unit: str = "s"

        # converted in configure
        self.is_read_stabilized: bool = False
        self.do_initial_tare: bool = False
        self.do_initial_zero: bool = False
        self.do_flow_calculation: bool = False
        self.time_factor: float = 1.0

        # protocol found in connect, "" before
        self.protocol: str = ""

        # reference weight of the software zero of the tws protocol, in g and in the selected weight unit
        self.weight_initial_g: Any = 0.0
        self.weight_initial: Any = 0.0

        # last weight and time of the flow calculation
        self.weight_last_g: float = 0.0
        self.weight_last: Any = 0.0
        self.time_last: float = 0.0

        self.results: list[Any] = []

    def update_gui_parameters(self, parameters: dict[str, Any]) -> dict[str, Any]:
        """Return the GUI fields; the time unit is shown only with the flow calculation."""
        new_parameters: dict[str, Any] = {
            "Weight unit": list(WEIGHT_UNITS),
            "": None,  # empty line
            "Read stabilized": False,
            "Initial tare": False,
            "Initial zero": False,
            " ": None,  # empty line
            "Flow calculation": False,
        }

        if parameters.get("Flow calculation", False):
            new_parameters["Time unit"] = list(TIME_FACTORS)

        return new_parameters

    def apply_gui_parameters(self, parameters: dict[str, Any]) -> None:
        """Store the GUI values and set the returned variables, which depend on the flow calculation."""
        self.weight_unit = parameters.get("Weight unit", "g")
        self.read_stabilized_setting = parameters.get("Read stabilized", False)
        self.initial_tare_setting = parameters.get("Initial tare", False)
        self.initial_zero_setting = parameters.get("Initial zero", False)
        self.flow_calculation_setting = parameters.get("Flow calculation", False)
        self.time_unit = parameters.get("Time unit", "s")

        self.variables = ["Weight", "Stable", "Overload"]
        self.units = [self.weight_unit, "", ""]
        self.plottype = [True, True, True]
        self.savetype = [True, True, True]

        if self.flow_calculation_setting:
            self.variables.append("Flow")
            self.units.append(f"{self.weight_unit}/{self.time_unit}")
            self.plottype.append(True)
            self.savetype.append(True)

    def connect(self) -> None:
        """Find out which protocol the balance uses: KCP answers the identification query, tws does not."""
        try:
            self.get_identification()
            self.protocol = KCP
        except Exception:  # any failure of the query means the older tws protocol
            self.protocol = TWS
            # SweepMe! < 1.5.7.6 closed the port after the failed read; reopen it through the port manager's Port
            if not self.port.port_properties.get("open", False):
                self.port.open()

    def initialize(self) -> None:
        """Query the identification and send the weight unit, both only supported by KCP."""
        # KCP '@' (reset to the state after switching on) and 'I0' (list of the implemented commands, a multi-line
        # answer) are not used yet.
        if self.protocol == KCP:
            self.get_identification()
            self.set_weight_unit(self.weight_unit)  # type: ignore[arg-type]

    def configure(self) -> None:
        """Convert the GUI values, then tare, zero and take the first weight of the flow calculation as selected."""
        if self.weight_unit not in WEIGHT_UNITS:
            msg = f"Weight unit '{self.weight_unit}' is not one of {', '.join(WEIGHT_UNITS)}."
            raise ValueError(msg)

        self.is_read_stabilized = bool(self.read_stabilized_setting)
        self.do_initial_tare = bool(self.initial_tare_setting)
        self.do_initial_zero = bool(self.initial_zero_setting)
        self.do_flow_calculation = bool(self.flow_calculation_setting)

        if self.do_flow_calculation:
            if self.time_unit not in TIME_FACTORS:
                msg = f"Time unit '{self.time_unit}' is not one of {', '.join(TIME_FACTORS)}."
                raise ValueError(msg)
            self.time_factor = TIME_FACTORS[self.time_unit]

        if self.do_initial_tare:
            self.tare()
            time.sleep(0.5)

        if self.do_initial_zero:
            self.zero()
        else:
            # without zero, read_result subtracts 0.0 for the tws protocol
            self.weight_initial_g = 0.0
            self.weight_initial = 0.0

        if self.do_flow_calculation:
            self.weight_last_g = self.get_weight_g(stable=False)[0]
            if self.weight_unit == "kg":
                self.weight_last = self.weight_last_g / 1000.0
            elif self.weight_unit == "g":
                self.weight_last = self.weight_last_g

            if self.protocol == TWS and self.do_initial_zero:
                self.weight_last = self.weight_last - self.weight_initial
            self.time_last = time.perf_counter()

    def adapt(self) -> None:
        """Wait for a stable weight before the measurement is requested, if a stabilized weight is read."""
        # Stabilizing here keeps the time between request and read short, so the time stamp of the Time module matches
        # better. The weight may still change until measure, and read_result then waits for it to stabilize again.
        if self.is_read_stabilized:
            self.get_weight_g(stable=True)

    def measure(self) -> None:
        """Request the weight."""
        self.request_weight()

    def read_result(self) -> None:
        """Read the weight and calculate the flow."""
        weight_g, is_stable, is_overload = self.read_weight_g(stable=self.is_read_stabilized)

        # software zero of the tws protocol
        if self.protocol == TWS:
            weight_g = weight_g - self.weight_initial

        weight = weight_g / 1000.0 if self.weight_unit == "kg" else weight_g

        self.results = [weight, is_stable, is_overload]

        # flow in the selected weight and time unit
        if self.do_flow_calculation:
            now = time.perf_counter()

            flow = (weight - self.weight_last) / (now - self.time_last) if now - self.time_last > 0.0 else float("nan")
            flow = flow * self.time_factor

            self.weight_last = weight
            self.time_last = now
            self.results.append(flow)

    def call(self) -> list[Any]:
        """Return weight, stable and overload state, and the flow if calculated."""
        return self.results

    # ------------------------------------------------------------------------------------------------------------------
    # Communication commands

    @command(returns=("identification",), reads="state")
    def get_identification(self) -> str:
        """Return the software identification number of the balance (KCP command I5)."""
        self.port.write("I5")
        return self.port.read()

    @command
    def set_weight_unit(self, weight_unit: WeightUnit) -> None:
        """Set the weight unit the balance shows and answers in (KCP only)."""
        self._check_kcp("set_weight_unit")
        self.port.write(f"U {weight_unit}")
        # confirmation of the balance, not evaluated
        self.port.read()

    @command
    def tare(self) -> None:
        """Tare the balance with the load on it."""
        if self.protocol == KCP:
            self.port.write("T")
            # confirmation of the balance, not evaluated
            self.port.read()
        elif self.protocol == TWS:
            self.port.write("t")
        else:
            self._check_kcp("tare")

    @command(composite=True)
    def zero(self) -> None:
        """Set the balance to zero without load; with the tws protocol the driver subtracts the current weight."""
        if self.protocol == KCP:
            # one instrument command, sent here as the tws protocol has no zero command
            self.port.write("Z")
            # confirmation of the balance, not evaluated
            self.port.read()
        elif self.protocol == TWS:
            # the old protocol has no zero, so the driver keeps the reference weight
            self.weight_initial_g = self.get_weight_g(stable=True)
            if self.weight_unit == "kg":
                self.weight_initial = self.weight_initial_g / 1000.0
            elif self.weight_unit == "g":
                self.weight_initial = self.weight_initial_g
        else:
            self._check_kcp("zero")

    @command
    def request_weight(self) -> None:
        """Request the weight; read_weight_g reads the answer."""
        # the unstabilized query: read_weight_g requests again until the weight is stable, if requested
        if self.protocol == KCP:
            self.port.write("SI")
        elif self.protocol == TWS:
            self.port.write("w")
        else:
            self._check_kcp("request_weight")

    @command(returns=("weight", "is_stable", "is_overload"), reads="last", composite=True)
    def read_weight_g(self, stable: bool = False) -> tuple[Grams, bool, bool | None]:
        """Read the weight requested by request_weight in g, whether it is stable and whether the balance is overloaded.

        With stable=True, the weight is requested again until it is stable. The overload state is None for KCP.
        """
        # reads the answers itself; only the repeated request of a stable weight is a command of its own
        answer = self.port.read()

        if self.protocol == KCP:
            return self._read_weight_kcp(answer, stable=stable)

        if self.protocol == TWS:
            return self._read_weight_tws(stable=stable)

        msg = f"Unknown protocol '{self.protocol}', connect to the balance first."
        raise ValueError(msg)

    @command(returns=("weight", "is_stable", "is_overload"), composite=True)
    def get_weight_g(self, stable: bool = False) -> tuple[Grams, bool, bool | None]:
        """Measure the weight in g, whether it is stable and whether the balance is overloaded."""
        self.request_weight()
        weight, is_stable, is_overload = self.read_weight_g(stable)
        return weight, is_stable, is_overload

    @command(returns=("weight", "is_stable", "is_overload"), composite=True)
    def get_weight_immediately_g(self) -> tuple[Grams, bool, bool | None]:
        """Measure the weight in g without waiting for it to stabilize."""
        self.request_weight()
        weight, is_stable, is_overload = self.read_weight_g(stable=False)
        return weight, is_stable, is_overload

    # ------------------------------------------------------------------------------------------------------------------
    # Helpers

    def _check_kcp(self, name: str) -> None:
        """Raise if the protocol is not KCP."""
        if self.protocol == KCP:
            return
        if self.protocol == TWS:
            msg = f"{name} is not supported by balances with the tws protocol."
        else:
            msg = f"{name} needs a connected balance, connect first."
        raise RuntimeError(msg)

    def _read_weight_kcp(self, answer: str, *, stable: bool) -> tuple[float, bool, bool | None]:
        """Parse a KCP weight answer such as 'S S 100.00 g', requesting it again until stable if requested."""
        is_overload = None  # not supported right now for KCP
        vals = answer.split()
        is_stable = vals[1] == "S"

        if vals[0] != "S":
            msg = f"Queried weight has wrong prefix: '{vals[0]}'."
            raise ValueError(msg)

        if vals[1] not in ["S", "D"]:
            msg = f"Queried weight has wrong status: '{vals[1]}'."
            raise ValueError(msg)

        if stable:
            while not is_stable and not self.is_run_stopped():
                self.request_weight()
                answer = self.port.read()
                vals = answer.split()
                is_stable = vals[1] == "S"

        weight = float(vals[2])
        unit = vals[3]

        if unit == "kg":
            weight = weight * 1000.0

        return weight, is_stable, is_overload

    def _read_weight_tws(self, *, stable: bool) -> tuple[float, bool, bool | None]:
        """Read a tws weight answer, requesting it again until stable if requested."""
        # to keep timeouts below 1 s, the weight is read immediately and requested again until it is stable
        answer = self.port.read()
        is_stable = "g" in answer
        is_overload = "=Overload=" in answer

        if stable:
            while not is_stable and not self.is_run_stopped():
                self.request_weight()
                answer = self.port.read()
                is_stable = "g" in answer
                is_overload = "=Overload=" in answer

        if is_overload:
            weight = float("nan")
        else:
            try:
                answer = answer[2:].replace(" ", "").replace("g", "")
                weight = float(answer)
            except ValueError as e:
                msg = f"Unable to interpret the weight: {answer!r}"
                raise ValueError(msg) from e

            if "kg" in answer:
                weight = weight * 1000.0

        return weight, is_stable, is_overload
