# GW Instek GPP-4323

SMU driver for the GW Instek GPP-4323 programmable linear DC power supply with four channels. It sources voltage or
current on one channel and returns voltage and current.

## Requirements

- Connection via COM (USB virtual COM port), 115200 baud.

## Parameters

- **SweepMode**: `Voltage in V` or `Current in A`.
- **Channel**: 1 to 4. Use one SMU module per channel.
- **Compliance**: the current limit in A when sourcing voltage, the voltage limit in V when sourcing current.

## Measurement output

| Variable | Unit |
|---|---|
| Voltage | V |
| Current | A |

## Procedure

- Initialize resets the power supply (`*RST`).
- Voltage, current and compliance are sent with three decimals.

## Contribution

We like to thank Tjorben Matthes for providing the initial version of this driver.
