# Logger (Keithley 6514)

**Module**: Logger

## Description

Reads currents with a Keithley 6514 electrometer over GPIB or RS-232, using the SCPI command set. Reading of voltage,
resistance or charge can be added on request.

## Requirements

- To use GPIB or RS-232, enable the interface in the menu of the instrument.
- GPIB factory default address: 14.
- RS-232: the driver uses 9600 baud and the terminator `<CR>`; set the instrument to the same values.

## Usage

At the start of the run the instrument is reset (`*RST`) and configured for current measurements. Each measurement
point triggers one reading (`READ?`).

## Parameters

- **Range** — `Auto` (autorange); fixed ranges can be added on request.
- **Rate** — the integration time: `Fast` (0.1 NPLC), `Medium` (1 NPLC) or `Slow` (10 NPLC).
- **Average** — the number of readings (1 to 100) the instrument averages with its repeating filter before it returns
  the averaged value; 1 switches the filter off. The median filter is always off.
- **Line frequency in Hz** — the frequency of your country's power line, 50 or 60 Hz.

## Returns

- **Current** in A.

## Limitations

- Only current measurements in autorange; zero check, zero correction and autozero are not set by the driver.

## Manual

[6514 Instruction Manual](https://download.tek.com/manual/6514-901-01(D-May2003)(Instruction).pdf)

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `set_line_frequency`,
`configure_current_measurement`, `set_median_filter`, `set_average_filter`, `set_average_filter_type`,
`set_average_count`, `set_nplc`, `set_current_autorange`, `get_current`, `read_error`, `read_error_count` and
`read_all_errors`.
