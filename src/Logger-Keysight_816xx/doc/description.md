# Keysight 816xx Lightwave power meter

This driver reads the optical power meter modules of the Keysight 8163A/B Lightwave Multimeter, 8164A/B Lightwave
Measurement System and 8166A/B Lightwave Multichannel System. It may also work for the HP 8153A.

It measures single values, or a list of values with the parameter logging of the instrument, triggered externally,
e.g. by a tunable laser during a wavelength sweep.

## Requirements

- Connection via GPIB.

## Parameters

- **Channel**: the channel of a power meter module with two heads; otherwise choose `1`.
- **Slot**: the slot of the mainframe the power meter module is in.
- **Power unit**: `W` or `dBm`.
- **Power range**: `Auto` or a fixed range from `+30 dBm` to `-110 dBm`.
- **Averaging in s**: the averaging time of each measurement.
- **Wavelength in nm**: the wavelength the power meter is calibrated for; `0` leaves the wavelength unchanged.
- **Mode**:
  - `Single`: one software-triggered measurement per point.
  - `Parameter Logging`: the instrument logs **Data points** values, each started by an external input trigger
    (**Trigger**: `External`). The list may need one data point more than the number of triggers you expect.

Several channels of one module can be used in the same branch, as one module per channel. They must use the same
auto or fixed range, the same averaging time and the same parameter logging configuration. The first channel
configures the shared settings and starts the trigger.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Power | W or dBm | the measured power, in `Parameter Logging` the list of logged values |

A power the instrument could not measure is returned as `nan`.

## Known limitations

- Some instruments always return W in parameter logging. In `Parameter Logging`, the driver leaves the instrument in W
  and calculates dBm itself.
- In `Parameter Logging`, the averaging time must be shorter than the time between two triggers; the driver raises a
  timeout error if the logging does not complete within twice the expected time, at least 15 s.
