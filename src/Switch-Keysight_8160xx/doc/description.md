# Keysight 8160xx tunable laser

This driver controls a Keysight 8160xx tunable laser module in a Lightwave mainframe (8163A/B, 8164A/B). It sets the
wavelength and the power, or runs a continuous wavelength sweep with lambda logging, which records the wavelength of
every sweep step. The driver is very close to the driver Switch-Keysight_N777x.

## Requirements

- Connection via GPIB.

## Parameters

- **SweepMode**: `None`, `Wavelength` (in nm) or `Power` (in the power unit).
- **Slot**: the slot of the mainframe the laser module is in.
- **Output Path**: `High Power`, `Low SSE`, or both, regulated by the high power or the low SSE path.
- **Wavelength in nm**: the wavelength if it is not swept; not shown in list mode.
- **Power unit**: `dBm` or `W`.
- **Power**: the power if it is not swept.
- **Mode**:
  - `Single`: the laser stays at the set wavelength.
  - `List`: a continuous wavelength sweep from **List Start in nm** to **List Stop in nm** with steps of **List Step
    in nm** at **Scan speed in nm/s** is run at every point. The laser sends an output trigger when a step finishes, so
    that a power meter can log one value per step. The wavelength cannot be swept by SweepMe! in this mode.

Wavelengths and powers are checked against the range the instrument reports; values outside raise an error.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Wavelength | nm | the set wavelength, in `List` mode the logged wavelengths of the sweep |
| Power | dBm or W | the output power read back from the instrument |

## Lifecycle

- Initialize: clears the status, presets the instrument and waits until the preset is done (up to the port timeout
  of 10 s). An empty slot gives an error.
- Configure: sets the output path, power unit, list sweep, power and wavelength.
- Power on / off: switches the laser output.

## Known limitations

- Changing the scan speed may change the allowed wavelength range. The instrument does not report an invalid scan
  range after a change of the speed; check the allowed wavelength range on the instrument screen.
- Only certain scan speeds are allowed, depending on the model.
- If the power read back differs by more than 5 % from the set power, the driver writes a note to the debug log; check
  the attenuator settings.
