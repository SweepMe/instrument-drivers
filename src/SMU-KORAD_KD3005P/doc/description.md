# KORAD KD3005P

SMU driver for the KORAD KD3005P programmable DC power supply (30 V, 5 A). It sources voltage or current and returns
voltage and current.

## Requirements

- Connection via COM (USB virtual COM port), 9600 baud.

## Parameters

- **SweepMode**: `Voltage in V` or `Current in A`.
- **Compliance**: the current limit in A when sourcing voltage, the voltage limit in V when sourcing current.

Values are sent with two decimals.

## Measurement output

| Variable | Unit |
|---|---|
| Voltage | V |
| Current | A |

If an answer is no number, the query is repeated once; if it fails again, NaN is returned.
