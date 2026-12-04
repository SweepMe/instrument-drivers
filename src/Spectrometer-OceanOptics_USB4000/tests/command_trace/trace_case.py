"""Command trace of Spectrometer-OceanOptics_USB4000: seabreeze 2.x calls of an integration time sweep, average 2.

The version on origin/main reads attributes of seabreeze 0.6 (minimum_integration_time_micros, _has_dark_pixels),
which the vendored seabreeze 2.11 does not have, so its old trace ends with an error.
"""

from typing import Any

from case import Case
from fake_library import FakeLibrary

PORT = "<SeaBreezeDevice USB4000:USB4F05021>"
PIXELS = 4


class SeaBreezeDevice:
    """A listed device; the driver selects it by its string."""

    def __str__(self) -> str:
        """Return the name seabreeze gives the device."""
        return PORT

    __repr__ = __str__


def libraries() -> dict[str, Any]:
    """Fake seabreeze.spectrometers: one USB4000 with four pixels, dark pixels and nonlinearity coefficients."""
    return {
        "seabreeze.spectrometers": FakeLibrary(
            "seabreeze.spectrometers",
            returns={
                "list_devices": [SeaBreezeDevice()],
                "model": "USB4000",
                "serial_number": "USB4F05021",
                "pixels": PIXELS,
                "_dp": True,
                "_nc": True,
                "integration_time_micros_limits": (10, 65535000),
                "wavelengths": [400.0, 500.0, 600.0, 700.0],
                "intensities": [10.0, 20.0, 30.0, 40.0],
            },
            reads=("model", "serial_number", "pixels", "_dp", "_nc", "integration_time_micros_limits"),
        ),
    }


CASE = Case(
    port=PORT,
    parameters={"SweepMode": "Integration time in s", "Trigger": "Internal", "IntegrationTime": 0.1, "Average": 2},
    values=[0.01, 0.5],
    libraries=libraries,
)
