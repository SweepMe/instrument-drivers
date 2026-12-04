"""Use the SemiProbe PILOT driver from a Python script with pysweepme ("pip install pysweepme")."""

from pathlib import Path

import pysweepme

# Port string as used in SweepMe!: "localhost" or the IP address of the PILOT computer
PORT_STRING = "127.0.0.1"

# The driver folder this example is in, and the folder containing it
DRIVER_NAME = Path(__file__).resolve().parents[1].name
DRIVERS_FOLDER = str(Path(__file__).resolve().parents[2])


def main(port_string: str = PORT_STRING) -> None:
    """Connect, read the stage position, move to a die and disconnect."""
    pilot = pysweepme.get_driver(DRIVER_NAME, DRIVERS_FOLDER, port_string)

    # connect() and disconnect() are semantic functions SweepMe! calls during a run; the other methods wrap single
    # commands of the PILOT software (https://wiki.sweep-me.net/wiki/Sequencer_procedure).
    pilot.connect()

    print(pilot.get_xy_position())

    pilot.switch_motor(True)
    pilot.move_die(5, 2)
    print(pilot.get_last_answer())
    pilot.switch_motor(False)

    pilot.disconnect()


if __name__ == "__main__":
    main(port_string=PORT_STRING)
