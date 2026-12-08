# Logger (Fluke 8842A)

**Module**: Logger

## Description

Reads DC and AC voltage, 2-wire and 4-wire resistance and DC and AC current with a Fluke 8842A digital multimeter
over GPIB. Each measurement point returns one reading and an overrange flag. Thanks to Gennaro Tortone (INFN Napoli)
for the initial version of this driver.

## Usage

- Connect the multimeter with GPIB (the 8842A has no other remote interface).
- Choose the measurement mode, range, reading rate and trigger mode in the module.
- With an external trigger mode, the driver waits up to 30 s per point for a trigger on the rear panel trigger input
  and reports a timeout error when none arrives.

## Requirements

- A GPIB adapter that SweepMe! lists through VISA. The driver reads the serial poll register (status byte) through
  VISA, so a Prologix GPIB-USB adapter, which SweepMe! drives without VISA, does not work.

## Parameters

- **Mode** — DC voltage, AC voltage, 2-wire resistance, 4-wire resistance, DC current or AC current.
- **Rate** — reading rate Fast, Medium or Slow.
- **Range** — autorange or a fixed range. Each range option names the full scale of every function it applies to,
  e.g. `2 V, 2 kOhm`.
- **Trigger** — `Auto` (continuous trigger), or an external trigger on the rear panel input with or without the
  settling delay.

At the start of the run the instrument is reset to its power-up state (`*`), its error register is cleared, the
reading suffix is switched on and a service request is enabled for overrange and data available.

## Outputs

- **DC voltage**, **AC voltage** in V, **Resistance** in Ohm, or **DC current**, **AC current** in A — the reading,
  named after the selected mode.
- **overrange** — 1 when the reading is out of range, else 0.

## Limitations

- The driver does not clear the output buffer of the 8842A before a reading.
- A run stop during the wait for an external trigger ends the wait; the point then returns NaN.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `clear_error_register`, `set_suffix`,
`set_srq_mask`, `set_function`, `set_range`, `set_reading_rate`, `set_trigger_mode`, `get_status_byte` and
`fetch_reading`.
