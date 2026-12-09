"""Command trace of Switch-NI_DAQmx: voltage sweep on ao1 of a USB-6001 within -5 V to 5 V."""

import types

from case import Case
from fake_library import FakeLibrary

DEVICE = types.SimpleNamespace(name="Dev1", product_type="USB-6001", serial_number=12345)


def libraries() -> dict:
    """Nidaqmx with one connected device."""
    returns = {"devices": [DEVICE]}
    return {
        "nidaqmx": FakeLibrary("nidaqmx", returns=returns, reads=("devices",), exports=("Task",)),
        "nidaqmx.system": FakeLibrary("nidaqmx.system", returns=returns, reads=("devices",), exports=("System",)),
    }


CASE = Case(
    port="Dev1 (USB-6001, SN:12345)",
    parameters={"AO Channel": "ao1", "Minimum voltage": -5.0, "Maximum voltage": 5.0},
    values=[1.25, -2.5],
    libraries=libraries,
)
