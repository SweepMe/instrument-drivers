# Omnicure S2000

Driver for the Omnicure S2000 UV spot curing lamp, used with the Switch module. The sweep value is the iris level.

## Requirements

- Connection via a COM port, 19200 baud, `CR` as termination.

## Parameters

- **SweepMode**: only `Intensity in %`, the iris level from 0 to 100 %.
- **Shutdown lamp**: turns the lamp off at the end of the run. Otherwise the lamp stays on, which avoids the warm-up
  time of the next run.

## Behaviour

- At the start, the driver connects, turns the lamp on and waits until the lamp is ready. This can take a while
  after the lamp was off; the run does not continue before.
- Each sweep value sets the iris level and opens the shutter. A value of 0 closes the shutter. Values below 0 or
  above 100 are limited to 0 and 100.
- At the end, the iris level is set to 1 %, the shutter is closed, the lamp is turned off if **Shutdown lamp** is
  selected, and the driver disconnects.
- Every command carries a checksum. A command whose answer is not the expected one is sent again, at most five
  times.
- Several modules can use the same lamp: the connection is opened only once per COM port.

## Measurement Output

| Variable | Unit |
|---|---|
| Intensity | % |

The iris level that was set.

## Commands

The driver offers the commands `set_iris` and `get_status`, e.g. for a CustomFunction script or pysweepme.
`get_status` returns the status bits by name, e.g. `LampOn`, `ShutterOpen` and `LampReady`.
