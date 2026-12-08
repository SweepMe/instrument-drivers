"""Fakes of the vendor libraries used by traced drivers; a case file returns them from its `libraries` function."""

from __future__ import annotations

import enum
import types
from typing import Any

import numpy as np
from fake_library import FakeLibrary


def labjack(serial_number: int = 470012345, device_type: int = 7) -> dict[str, Any]:
    """The LJM library of LabJack (`from labjack import ljm`): a register store, one T7 on USB.

    A written register reads back what was written; any other register reads 1.0.
    """
    registers: dict[str, float] = {}

    def write_name(handle: int, name: str, value: float) -> None:
        registers[name] = value

    def write_names(handle: int, count: int, names: list[str], values: list[float]) -> None:
        registers.update(zip(names, values, strict=False))

    def read_name(handle: int, name: str) -> float:
        return registers.get(name, 1.0)

    def read_names(handle: int, count: int, names: list[str]) -> list[float]:
        return [registers.get(name, 1.0) for name in names]

    error = type("LJMError", (Exception,), {})
    return {
        "labjack.ljm": FakeLibrary(
            "labjack.ljm",
            returns={
                "openS": 1,
                "listAllS": (1, [device_type], [1], [serial_number], [0]),
                "getHandleInfo": (device_type, 1, serial_number, 0, 0, 0),
                "eWriteName": write_name,
                "eWriteNames": write_names,
                "eReadName": read_name,
                "eReadNames": read_names,
            },
            # ljm.ljm._staticLib tells the driver that LabJackM.dll is loaded
            objects={"LJMError": error, "ljm": types.SimpleNamespace(_staticLib=object(), LJMError=error)},
            signatures={
                "openS": ("deviceType", "connectionType", "identifier"),
                "eWriteName": ("handle", "name", "value"),
                "eWriteNames": ("handle", "numFrames", "aNames", "aValues"),
                "eReadName": ("handle", "name"),
                "eReadNames": ("handle", "numFrames", "aNames"),
            },
        ),
    }


def virtualbench(samples: int = 8) -> dict[str, Any]:
    """Pyvirtualbench of NI VirtualBench: the oscilloscope returns a ramp of samples on channel 1."""
    library = FakeLibrary(
        "pyvirtualbench",
        exports=("PyVirtualBench", "PyVirtualBenchException", "Waveform"),
        objects={"MsoCoupling": enum.IntEnum("MsoCoupling", {"AC": 0, "DC": 1})},  # as in pyvirtualbench
    )
    root = library.root
    library.returns.update(
        {
            "query_timing": lambda: (1.0e6, 1.0e-3, 0.0, root.MsoSamplingMode.SAMPLE),
            "query_acquisition_status": lambda: root.MsoAcquisitionStatus.ACQUISITION_COMPLETE,
            "read_analog_digital_u64": lambda: ([0.1 * i for i in range(samples)], 1, 0, [], [], 0, 0, 0),
            "get_library_version": "1.0",
        },
    )
    return {"pyvirtualbench": library}


def opencv(height: int = 4, width: int = 6) -> dict[str, Any]:
    """OpenCV (cv2) with one camera that delivers a black BGR frame; encoding gives a few bytes."""
    library = FakeLibrary(
        "cv2",
        returns={
            "isOpened": True,
            "read": lambda: (True, np.zeros((height, width, 3), dtype=np.uint8)),
            "cvtColor": lambda frame, code: frame,
            "imencode": lambda suffix, frame: (True, np.zeros(16, dtype=np.uint8)),
            "imwrite": True,
        },
        objects={"CAP_MSMF": 1400, "CAP_ANY": 0, "CAP_DSHOW": 700, "COLOR_BGR2RGB": 4},
    )
    return {"cv2": library}


def yoctopuce() -> dict[str, Any]:
    """The Yoctopuce library with one Yocto-0-10V-Tx online; the output reads back the voltage set last."""
    state = {"voltage": 0.0}

    def set_voltage(voltage: float) -> int:
        state["voltage"] = voltage
        return 0

    shared: dict[str, Any] = {
        "RegisterHub": 0,
        "isOnline": True,
        "set_currentVoltage": set_voltage,
        "get_currentVoltage": lambda: state["voltage"],
        "get_productName": "Yocto-0-10V-Tx",
        "get_serialNumber": "TX010V01-12345",
        "get_firmwareRelease": "1",
        "nextVoltageOutput": None,
    }
    api = FakeLibrary(
        "yoctopuce.yocto_api",
        returns=shared,
        objects={"SUCCESS": 0},
        exports=("YAPI", "YRefParam", "YModule"),
    )
    output = FakeLibrary("yoctopuce.yocto_voltageoutput", returns=shared, exports=("YVoltageOutput",))
    return {"yoctopuce.yocto_api": api, "yoctopuce.yocto_voltageoutput": output}
