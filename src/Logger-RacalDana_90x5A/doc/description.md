# Racal-Dana 9015A/9035A

Logger driver for the Racal-Dana 9000A series frequency counters 9015A and 9035A. It measures frequency, period, time
interval, ratio and totals, and on the models 90x5-11A also pulse rise time, fall time and width.

## Requirements

- Connection via GPIB. The timeout of 13 s covers the longest gate time of 10 s.

## Parameters

- **Mode**: the measurement. Frequencies from 100 MHz to 500 MHz can only be measured on channel C of the 9035A; the
  9015A has no prescaler card for channel C. Channels A and B are limited to 0 to 100 MHz on all models. Modes without
  a channel can be used on channel A, or together with channel B depending on **Input Config**, but never on channel B
  alone. The pulse modes need a 90x5-11A.
- **Gate/Timer Multiplier**: multiplier of the timebase. The label says for which modes a value is available.
  `As is` keeps the setting of the counter.
- **Input Config**: channels A and B separate or common, or a test with the internal 10 MHz clock.
- **Slope and Coupling Ch. A**, **Slope and Coupling Ch. B**: trigger slope and AC or DC coupling.
- **Inverting result 1/x**: returns the reciprocal of the result. For frequencies below 10 kHz, measuring the period
  and inverting it gives more resolution in a reasonable time, e.g. 5 instead of 2 digits at 1 kHz.
- **Totalizer Time Period (s)**: counting time of the `Totalizer` mode, an integer.
- **Trigger Mode Ch. A**, **Trigger Mode Ch. B**: automatic trigger level at the start of the run, automatic before
  each measurement, or manual with **Trigger Level Ch. A Voltage (if MANUAL)** and
  **Trigger Level Ch. B Voltage (if MANUAL)**, -320 V to 319 V.
- **Minimum Trigger Speed**: the lowest frequency for which the automatic trigger level works.
- **Show results on instrument display**: no display (fastest reading rate), after the transfer, or immediately.
- **Overflow handling**: an overflow returns 1E+09 or stops the run with an error.
- **Input Impedance Ch. A**, **Input Impedance Ch. B**: shown, but not sent to the counter yet.

## Measurement output

| Variable | Unit |
|---|---|
| name of the selected **Mode**, with ` (inverted)` if inverted | Hz, s, A/B, or their reciprocal |

A result of exactly 0 Hz is returned as 0.
