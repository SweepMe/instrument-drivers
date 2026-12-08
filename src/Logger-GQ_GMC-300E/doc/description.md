# Logger (GQ GMC-300E)

**Module**: Logger

## Description

Reads the counts per minute of a GQ GMC-300E Geiger counter over its USB serial port (COM, 57600 baud).

## Usage

- Connect the counter via USB and select its COM port; the driver has no parameters.
- The counts per minute are queried at every point of the sequence. If the counter does not answer within 1 s, the
  value is NaN.

## Returns

- **Counts** in 1/min.

## Commands

In Instrument Control the driver offers `get_counts_per_minute` and `get_identification` (model and firmware
version).
