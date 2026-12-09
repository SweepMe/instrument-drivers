"""Command trace of Switch-AMF_LSPone-Series: amfTools faked, one pump finds the port, two points.

The driver talks to the pump through the vendored amfTools library, not through a SweepMe! port. The fake records
every library call; the pump is homed, idle and reports valve 2.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from case import Case
from fake_library import FakeLibrary

PORT = "COM5"


def amftools() -> dict[str, Any]:
    """AmfTools with one LSPone on PORT."""
    library = FakeLibrary("amfTools")
    library.returns.update(
        {
            "getProductList": [SimpleNamespace(comPort=PORT)],
            "getHomeStatus": True,
            "getPumpStatus": 0,
            "getValvePosition": 2,
            "getFlowRate": 100.0,
            "getPlungerCurrent": 3,
        },
    )
    return {"amfTools": library}


CASE = Case(
    port=PORT,
    parameters={"Volume in µl": 200, "Valve": 2, "Wait for pump finish": True},
    values=[1, 2],
    libraries=amftools,
)
