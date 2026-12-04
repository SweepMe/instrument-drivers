# Advantest R6552

Logger driver for the Advantest R6552 digital multimeter. It measures one quantity per point in auto range.

## Requirements

- Connection via GPIB or COM.

## Parameters

- **Mode**: DC voltage, AC voltage, DC current, AC current, 2-wire or 4-wire resistance (also low power), frequency,
  diode voltage or ripple voltage.
- **Range**: auto range only.
- **Sampling**: `Freerun` or `Hold`.
- **Rate**: `Fast`, `Medium` or `Slow`.
- **Auto zero**: `Off`, `On` or `Once`.
- **Input terminal**: `Front` or `Rear`.

## Measurement output

One variable, named after the selected mode:

| Mode | Variable | Unit |
|---|---|---|
| DC voltage, AC voltage | DC voltage, AC voltage | V |
| DC current, AC current | DC current, AC current | A |
| Resistance modes | Resistance | Ohm |
| Frequency | Frequency | Hz |
| Diode | Diode voltage | V |
| Ripple V | Ripple | V |

## Procedure

- Initialize: resets all parameters (`Z`) and selects the data format with header (`H1`).
- Each measurement is triggered with `MD?` on COM and `E` on GPIB; the three header letters of the answer are removed.
