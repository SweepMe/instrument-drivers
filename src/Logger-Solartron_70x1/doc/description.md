# Solartron 70x1

Logger driver for the Solartron 7061, 7071 and 7081 digital multimeters. It measures DC and AC voltage, DC and AC
current, resistance and True Ohm resistance, triggered by software or by the external trigger input.

## Requirements

- Connection via GPIB. The timeout of 22 s allows an integration time of 20 s.

## Parameters

- **Mode**: `Voltage DC`, `Voltage AC`, `Current DC`, `Current AC`, `Resistance` or `True Ohm Resistance`. True Ohm
  measures low resistances with compensation of thermal voltages.
- **Resolution**: 4 to 8 digits. 8 digits are only available on the 7081, 7 digits only on the 7071 and 7061.
- **Range**: `Auto`, `Fixed` (keeps the range that is selected when the run starts) or a full scale value. The
  combination of **Mode** and **Range** is not checked, as it depends on the model.
- **NPLC**: integration time. `Fast (0.1s)` gives 5 digits, `Normal (0.2s)` 6 digits, `Slow (2.0s)` 7 digits;
  `Very Slow (20.0s)` corresponds to 1000 PLC at 50 Hz.
- **Filter**, **Drift Correction**: switch the filter and the drift correction (every 15 min) on or off.
- **Use stored NULL comp.**: use a null offset that was stored in the instrument before.
- **Initialize on Start**: initialize the multimeter like a cold start at the start of the run; this takes 3 s.
- **External Trigger**: `ON` waits at every point for a pulse at the external trigger input, with the edge set by
  **Ext. Trig. Edge** and debouncing of mechanical relays by **Ext. Trig. Debounce**. The read waits until the timeout.

## Measurement output

| Variable | Unit |
|---|---|
| name of the selected **Mode** | V, A or Ohm |

## Limitations

- The channel scanner and the "Output Fast" mode are not implemented.
- At the end of the run, the auto trigger is switched on again, so that the display shows updated values.
