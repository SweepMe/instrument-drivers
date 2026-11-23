"""Integration tests of the Velox temperature driver against a running Velox software or its simulator.

They change the chuck temperature and run only when the environment variable VELOX_PORT names the Velox message
server, e.g. VELOX_PORT=localhost.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from pathlib import Path

import pysweepme
import pytest

DRIVERS_PATH = str(Path(__file__).resolve().parents[3])
DRIVER_NAME = "Temperature-FormFactor_Velox"
VELOX_PORT = os.environ.get("VELOX_PORT", "")

HEATING = 1
COOLING = 2
HEATING_TIMEOUT = 600  # s

pytestmark = pytest.mark.skipif(not VELOX_PORT, reason="set VELOX_PORT to the Velox message server to run")


@pytest.fixture
def driver() -> Iterator[pysweepme.EmptyDevice]:
    """Load the driver, connect to Velox, and close the connection in the end."""
    velox_driver = pysweepme.get_driver(DRIVER_NAME, DRIVERS_PATH, VELOX_PORT)
    velox_driver.apply_gui_parameters(
        {
            "Port": VELOX_PORT,
            "SweepMode": "Temperature",
            "TemperatureUnit": "C",
            "MeasureT": True,
            "ReachT": True,
            "Sensor": "Main",
        },
    )
    velox_driver.connect()
    yield velox_driver
    velox_driver.stop_heat_chuck()
    velox_driver.disconnect()


def test_get_and_set_temperature(driver: pysweepme.EmptyDevice) -> None:
    """Test the temperature reader and the setpoint."""
    temperature = driver.get_temperature("Main", "C")
    assert isinstance(temperature, float)

    target_temperature = 100.0
    driver.set_temperature_setpoint(target_temperature, "C")
    assert driver.get_target_temperature("C") == target_temperature


def test_read_status(driver: pysweepme.EmptyDevice) -> None:
    """Test the chuck status while heating and cooling."""
    current_temperature = driver.get_temperature("Main", "C")

    driver.set_temperature_setpoint(current_temperature + 20, "C")
    time.sleep(1)
    assert driver.get_chuck_status() == HEATING

    driver.set_temperature_setpoint(current_temperature - 20, "C")
    time.sleep(1)
    assert driver.get_chuck_status() == COOLING


def test_measuring_while_heating(driver: pysweepme.EmptyDevice) -> None:
    """Test that the temperature can be measured while the chuck heats."""
    current_temperature = driver.get_temperature("Main", "C")
    heating_temperature = current_temperature + 20
    driver.set_temperature_setpoint(heating_temperature, "C")
    time.sleep(1)

    deadline = time.monotonic() + HEATING_TIMEOUT
    while not driver.is_temperature_reached():
        assert time.monotonic() < deadline, f"setpoint not reached within {HEATING_TIMEOUT} s"
        assert isinstance(driver.get_temperature("Main", "C"), float)
        time.sleep(1)
