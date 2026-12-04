"""Command trace of Logger-NI_VirtualBench: DC current measurement of the digital multimeter."""

from case import Case
from fake_library import FakeLibrary
from library_fakes import virtualbench


def libraries() -> dict:
    """Pyvirtualbench with a multimeter reading, and win32com that the old driver imports."""
    fakes = virtualbench()
    fakes["pyvirtualbench"].returns.update({"read": 0.0123})
    fakes["win32com"] = FakeLibrary("win32com")
    return fakes


CASE = Case(
    port="VB8012-30A2D5B",
    parameters={"Mode": "DC current"},
    libraries=libraries,
)
