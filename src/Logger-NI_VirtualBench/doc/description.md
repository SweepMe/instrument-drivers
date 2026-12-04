# Logger (NI VirtualBench)

**Module**: Logger

## Description

Measures with the digital multimeter of a National Instruments VirtualBench. The communication goes through the C
library `nilcicapi.dll` of the VirtualBench driver, using the Python wrapper `pyvirtualbench` that comes with the
driver.

## Requirements

- The [VirtualBench software](https://www.ni.com/en/support/downloads/drivers/download.virtualbench-software.html)
  must be installed. Afterwards, the VirtualBench instruments are found with the "Find ports" button.

## Parameters

- **Mode** — the measurement function: DC voltage, AC voltage, DC current, AC current, resistance or diode, with
  automatic range.

At the start of the run the multimeter is reset.

## Returns

- **Voltage** in V — the measured value. In the current, resistance and diode modes the value is in A, Ohm or V,
  but the column keeps its name and unit.

## Commands

In Instrument Control the driver offers `reset`, `set_measurement_function` and `get_measurement`. The VirtualBench
has no identification command.
