# KORAD KWR100

SMU driver for the KORAD KWR100 series programmable DC power supplies. It sources voltage or current and returns
voltage and current.

## Requirements

- Connection via COM (USB virtual COM port), 115200 baud.
- At the start of the run, the driver checks that the identification contains "KWR".

## Parameters

- **SweepMode**: `Voltage in V` or `Current in A`.
- **Channel**: the device address 1 to 99 of a power supply on a bus, added to every command; `None` for a single
  power supply.
- **Compliance**: the current limit in A when sourcing voltage, the voltage limit in V when sourcing current.

Voltages are sent with two decimals, currents with three.

## Measurement output

| Variable | Unit |
|---|---|
| Voltage | V |
| Current | A |
