# ruff: noqa: T201, INP001
"""Run a staircase sweep on channel 2 with synchronous sources on channels 1 and 3, using the driver with pysweepme.

See the source code of the driver for all commands and their docstrings. To use this example in your own project,
change the driver path. Install pysweepme with "pip install pysweepme".
"""

from pathlib import Path

import pysweepme

DRIVER_NAME = "SMU-Agilent_415x"
DRIVER_PATH = str(Path(__file__).resolve().parents[2])  # the folder of the drivers, change it in your own project
PORT_STRING = "GPIB0::17::INSTR"  # port as used in SweepMe!


def main(port_string: str = PORT_STRING) -> None:
    """Run a staircase sweep and print the measured data."""
    # get_driver takes the name of the driver, the folder of the drivers and the port string
    ag415x = pysweepme.get_driver(DRIVER_NAME, DRIVER_PATH, port_string)

    ag415x.reset()
    ag415x.set_user_mode()
    ag415x.clear_buffer()
    ag415x.set_autozero(False)
    ag415x.set_data_format(1, 2)

    ag415x.set_nplc(1)  # short integration time (Fast)
    ag415x.set_integration_time(3, 320e-3)
    ag415x.set_integration_time(1, 640e-6)
    ag415x.set_average(1)

    ag415x.set_measurement_mode(2, [1, 2, 3])  # staircase sweep with channels 1, 2 and 3

    # channel 2: linear sweep from 0 V to 10 V with 11 points, auto range, 1 mA compliance
    ag415x.set_sweep_voltage(2, 1, 0, 0.0, 10.0, 11, 1e-3)

    # channels 1 and 3: constant 0 V and 10 V during the sweep, auto range, 1 mA compliance
    ag415x.set_sweep_synchronous_voltage(1, 0, 0.0, 0.0, 1e-3)
    ag415x.set_sweep_synchronous_voltage(3, 0, 10.0, 10.0, 1e-3)

    ag415x.execute_measurement()
    ag415x.port.query("*OPC?")  # wait until the sweep has finished

    print("Number of points in buffer:", ag415x.get_number_data())
    print("RMD? response:", ag415x.read_measurement_data())


if __name__ == "__main__":
    main(port_string=PORT_STRING)
