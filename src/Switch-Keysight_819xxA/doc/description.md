# Keysight 819xxA compact tunable laser

This driver controls a Keysight 819xxA compact tunable laser source in a Keysight 816xB mainframe. It sets and sweeps
the wavelength or the power. For other modules, such as power meters and attenuators, use the other Keysight drivers.

## Requirements

- Connection via GPIB or TCPIP.

## Parameters

- **SweepMode**: `Wavelength`, `Power` or `None`. The swept quantity is set at every point; the parameter of the same
  name below is then not used.
- **Slot**: the slot of the mainframe the laser is in.
- **Wavelength unit**: `nm`, `µm`, `mm`, `m` or `pm`, for **Wavelength**, the sweep value and the returned wavelength.
- **Wavelength**: the wavelength if it is not swept.
- **Power unit**: `dBm`, `W` or `mW`. For `mW`, the instrument works in W and the driver converts the values.
- **Power**: the power if it is not swept.

A power outside the range of the instrument raises an error.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Wavelength | the selected wavelength unit | the wavelength read back from the instrument |
| Power | the selected power unit | the power read back from the instrument |

## Lifecycle

- Initialize: resets the instrument and clears its status.
- Configure: sets the power unit, reads the wavelength and power ranges, and sets power and wavelength if they are not
  swept. Errors of the instrument are written to the debug log.
- Power on / off: switches the laser.
- Reach: waits until the instrument has completed the setting.
