# Manson HCS-3xxx

SMU driver for the Manson HCS-3xxx series switching power supplies. It sources voltage or current and returns voltage
and current.

## Requirements

- Connection via COM (USB virtual COM port), 9600 baud.

## Parameters

- **SweepMode**: `Voltage in V` or `Current in A`.
- **Compliance**: when sourcing voltage, the overcurrent protection and the current limit in A; when sourcing current,
  the overvoltage protection and the voltage limit in V.

Voltages and currents are sent in steps of 0.1 V or 0.1 A, rounded down. The lowest voltage is 0.8 V.

## Usage

- A negative sweep value switches the output off; the next value of 0 or more switches it on again.
- At the start and at the end of the run, the lowest value is set: 0.8 V when sourcing voltage, 0 A when sourcing
  current.
- Setting the sweep value and reading the values are repeated up to 5 times if the serial communication fails.

## Measurement output

| Variable | Unit |
|---|---|
| Voltage | V |
| Current | A |

While the output is off, NaN is returned.
