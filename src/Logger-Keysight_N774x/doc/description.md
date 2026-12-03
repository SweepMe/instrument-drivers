# Keysight N774x multiport power meter

This driver reads one channel of a Keysight N774x multiport optical power meter. Add one module per channel that you
want to use.

## Requirements

- Connection via GPIB or TCPIP.

## Parameters

- **Channel**: the channel (power meter head), `1` to `4`.
- **Power unit**: `dBm`, `W` or `mW`. For `mW`, the instrument measures in W and the driver converts the value.
- **Wavelength unit**: the unit of **Operating wavelength** and of the returned wavelength: `nm`, `µm`, `mm`, `m` or
  `pm`.
- **Operating wavelength**: the wavelength the power meter is calibrated for. To change it during a run, hand over the
  value of another module with the parameter syntax `{...}`; only the wavelength is then set again.
- **Range**: `Auto`.
- **Averaging time in s**: the averaging time of each measurement.
- **Auto gain**: `As is` leaves the setting unchanged, `On` or `Off` sets it. Only newer models have this feature.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Power | the selected power unit | the measured power |
| Operating wavelength | the selected wavelength unit | the wavelength the power meter is calibrated for |

## Lifecycle

- Initialize: reads the identification and resets the instrument.
- Configure: sets the absolute power reference state, a power reference of 0 W, the power unit, the wavelength, the
  range, the averaging time, the auto gain, and switches the continuous trigger off.
- Measure: reads the power once per point.
- Unconfigure: switches the continuous trigger on again.

## Known limitations

- The instrument returns the power in W in the absolute reference state, also if the power unit is set to dBm.
