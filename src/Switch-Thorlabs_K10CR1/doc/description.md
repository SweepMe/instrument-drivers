# Thorlabs K10CR1

Switch driver for the Thorlabs K10CR1 motorized rotation stage. It supports homing, absolute moves and position sweeps
in degree, and stops a move when the SweepMe! run is stopped.

## Requirements

- Thorlabs Kinesis, installed with the same bitness as SweepMe! (64-bit for SweepMe! 1.6), from the
  [Thorlabs Kinesis download page](https://www.thorlabs.com/newgrouppage9.cfm?objectgroup_id=10285). The driver loads
  the Kinesis .NET libraries from `C:\Program Files\Thorlabs\Kinesis`.
- Close the Kinesis app during the run, as the driver talks to the stage directly.
- Select the serial number of the stage as port with **Find ports**.

## Parameters

- **SweepMode**: `Position`, the absolute position in degree.
- **Go home at start**: home the stage once at the start of the run. The stage is also homed if it needs homing.
  Homing moves the stage to 0 degree; afterwards the positions are correct.
- **Go home at end**: home the stage at the end of each branch the stage is involved in.
- **Timeout in s**: maximum time of a move.
- **Acceleration**: in degree/s², at most 20.
- **Max velocity**: in degree/s, at most 10. The limits are checked by the driver, as the Thorlabs configuration
  does not reject bad values, which leads to erratic or skipped movements.
- **Backlash correction**: in degree, for negative moves.
- **Kinesis simulator**: use devices simulated by the Kinesis Simulator software, for testing. A run is needed before
  **Find ports** finds simulated devices.

## Measurement output

| Variable | Unit |
|---|---|
| Position | degree (shown without unit) |

## Notes

- The SweepMe! user interface can become unresponsive while **Apply** in the Test section runs a large move.
- Once the simulation mode was used, simulated devices are listed by **Find ports** until SweepMe! is restarted.
