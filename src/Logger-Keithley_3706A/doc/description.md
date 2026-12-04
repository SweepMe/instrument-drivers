# Keithley 3706A multimeter

This driver gives access to the multimeter of the Keithley 3706A system switch (also 3706A-NFP). It measures once per
point, or scans a list of channels and returns one value per channel. To control only the switching matrix, use the
driver Switch-Keithley_3706A.

The driver was tested only for some use cases. Test it for your scenario before you use it productively.

## Requirements

- Connection via USB or GPIB. The instrument is programmed with TSP commands.
- Scanning needs a switch card with the channels of the channel list.

## Parameters

- **Mode**: the measurement function, e.g. `Voltage DC`, `Current AC`, `Four wire ohms`, `Temperature`.
- **Average**: the number of readings per measurement (and per channel when scanning); the driver returns their mean.
- **NPLC**: the integration time in power line cycles: `Fast (0.1)`, `Medium (1.0)` or `Slow (10.0)`.
- **Range**: `Auto` or a fixed range in the unit of the mode.
- **Autodelay**: switches the automatic delay before each measurement on or off.
- **Line sync**: synchronises the measurements to the power line.
- **Scanning**: scans the channels of **Channel list** with the multimeter configuration; scanning is not faster than
  switching the channels separately.
- **Channel list**: the channels to scan, separated by `;`, e.g. `1101;1201;1301`. Each entry may itself be a channel
  list of the instrument, e.g. `1101,1911`.
- **Channel names**: the names of the channels, separated by `;`, in the order of **Channel list**. A channel without
  a name is named by its channel number.

## Measurement Output

Without scanning, one variable named after the mode, e.g. `Voltage` in V, `Current` in A, `Resistance (four wire)` in
Ohm, `Frequency` in Hz, `Period` in s or `Temperature` in K.

With scanning, one such variable per channel, followed by the channel name, e.g. `Voltage a`.

## Lifecycle

- Configure: sets the function, autozero once, autodelay, range, line sync, NPLC and count; when scanning, saves the
  configuration and creates a scan with one step per channel; creates the reading buffer `buffer1`.
- Measure: starts the scan in the background or measures into `buffer1`.
- Call: waits until the scan has finished and reads `buffer1`.

## Known limitations

- In the mode `Temperature`, the driver sets the temperature unit of the instrument to Kelvin. The type of the
  temperature sensor is not set by the driver; set it on the instrument.

## Contribution

We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the initial version of this
driver.
