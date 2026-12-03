# Keysight N777x tunable laser

This driver controls a Keysight N777x tunable laser. It sets and sweeps the wavelength or the power, or runs a
continuous wavelength sweep with lambda logging, which records the wavelength of every sweep step.

**Safety warning**: you are responsible for the safe operation of the laser and for checking that the laser is in a
safe state after each SweepMe! run.

## Requirements

- Connection via GPIB, USBTMC or TCPIP.
- The laser safety key must be turned; the driver checks it at the start of the run.

## Parameters

- **Power level**: the power if it is not swept.
- **Power unit**: `dBm`, `W` or `mW`. For `mW`, the instrument works in W and the driver converts the values.
- **Wavelength**: the wavelength if it is not swept; not shown in list mode.
- **Wavelength unit**: `nm`, `µm`, `mm`, `m` or `pm`; not shown in list mode.
- **SweepMode**: `None`, `Wavelength` or `Power`.
- **Mode**:
  - `Single`: the laser stays at the set wavelength. **Trigger** sets the trigger configuration: `Default`,
    `Disabled` or `Pass trough`.
  - `List`: a continuous wavelength sweep from **List Start in nm** to **List Stop in nm** with steps of **List Step
    in nm** at **Scan speed in nm/s** is run at every point. The laser sends an output trigger at the end of each step,
    so that a power meter can log one value per step. The power can be set or swept; the wavelength cannot be swept by
    SweepMe! in this mode. The previous trigger configuration is restored when leaving the branch.

The scan speed can only be set to discrete values, depending on the model; see the manual or the instrument screen.
Wavelengths and powers outside the range the instrument reports raise an error.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Wavelength | the selected wavelength unit (nm in list mode) | the wavelength read back, in list mode the logged wavelengths |
| Power | the selected power unit | the power read back from the instrument, in list mode once per logged wavelength |

## Lifecycle

- Initialize: resets the instrument, clears the status, sets the power unit, reads the power and wavelength ranges and
  checks the laser safety key.
- Configure: sets the trigger configuration or the list sweep, the power and the wavelength.
- Power on / off: switches the laser.
- Deinitialize: reads the error queue.
