# Logger (Keithley 6487)

**Module**: Logger

## Description

Measures the current with a Keithley 6487 picoammeter over GPIB or RS-232 and can apply a voltage with its built-in
voltage source.

## Usage

- **Voltage source**: switch on `Use voltage source`, enter the voltage in V and select the voltage range and the
  current limit. To sweep the voltage, add a Sweep module and paste its parameter with brackets from the parameter
  window into the `Source voltage in V` field (see the
  [parameter system](https://wiki.sweep-me.net/wiki/Parameter_system)). The source voltage can be changed during a
  run.
- **Interlock**: the 6487 has a built-in interlock that works with the voltage source. It keeps the source from
  operating in the 50 V and 500 V ranges, and optionally in the 10 V range. To switch the source output on, short pins
  1 and 2 of the INTERLOCK connector.

## Requirements

- RS-232 runs at 9600 baud with carriage return as terminator; set the instrument to match.

## Parameters

- **Use voltage source**: apply the source voltage during the run.
- **Source voltage in V**, **Source voltage range** (10, 50 or 500 V), **Source current limit** (25 µA, 250 µA,
  2.5 mA; 25 mA only in the 10 V range).
- **Rate**: integration time, Fast (0.1 NPLC), Medium (1 NPLC) or Slow (5 NPLC).
- **Current range**: Auto or a fixed range from 2 nA to 20 mA.
- **Average**: number of readings averaged by the repeating filter, from 1 to 100; 1 switches the filter off.
- **Autozero**: corrects drifts caused by temperature changes, but slows down the readings.
- **Perform zero check**: performs a zero check on the 2 nA range at the start of the run and acquires the value of
  the offset correction.
- **Use zero correction**: applies the offset correction found by the zero check.

## Returns

- **Current** in A.

## Known issues

- A correction value acquired manually on the instrument cannot be used, because the instrument is reset at the start
  of the run, which overwrites it.
- If the current exceeds a manually selected range, the instrument returns +9.91e37 and shows "OVERFLOW".

## Commands

In Instrument Control the driver offers `get_identification`, `get_current`, `reset`, `set_median_filter`,
`set_advanced_filter`, `set_average`, `set_average_control`, `set_average_count`, `set_nplc`, `set_autorange`,
`set_current_range`, `set_zero_check`, `initiate`, `acquire_zero_correction`, `set_zero_correction`, `set_autozero`,
`set_source_voltage_range`, `set_source_current_limit`, `set_source_voltage` and `set_source_output`.
