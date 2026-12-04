"""Command trace of SMU-NI_VirtualBench: voltage sweep on the +25V channel; compliance raised to the 10 mA minimum."""

import types

from case import Case
from fake_library import FakeLibrary
from library_fakes import virtualbench


def libraries() -> dict:
    """Pyvirtualbench with the power supply readings, and win32com that the old driver imports."""
    fakes = virtualbench()
    fakes["pyvirtualbench"].returns.update(
        {
            "query_voltage_output": lambda *_args, **_kwargs: (
                types.SimpleNamespace(value=1.5),
                types.SimpleNamespace(value=0.01),
            ),
            "read_output": lambda *_args, **_kwargs: (1.49, 0.002, False),
        },
    )
    fakes["win32com"] = FakeLibrary("win32com")
    return fakes


CASE = Case(
    port="VB8012-30A2D5B",
    parameters={"SweepMode": "Voltage in V", "Channel": "+25V", "Compliance": 1e-3},
    values=[1.5, 3.0],
    libraries=libraries,
)
