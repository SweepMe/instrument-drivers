# SMU (NI VirtualBench)

**Module**: SMU

## Description

Uses the power supply of a National Instruments VirtualBench as a source: the +6V, +25V or -25V channel is set to a
voltage with a current limit, or to a current with a voltage limit. The communication goes through the C library
`nilcicapi.dll` of the VirtualBench driver, using the Python wrapper `pyvirtualbench` that comes with the driver.

## Requirements

- The [VirtualBench software](https://www.ni.com/en/support/downloads/drivers/download.virtualbench-software.html)
  must be installed. Afterwards, the VirtualBench instruments are found with the "Find ports" button.

## Parameters

- **SweepMode** — `Voltage in V` or `Current in A`.
- **Channel** — `+6V`, `+25V` or `-25V`.
- **Compliance** — the current limit in A (voltage mode) or the voltage limit in V (current mode). In voltage mode
  the current limit must be between 10 mA and 1 A; a value outside is set to the nearest limit, with a message.
- **RouteOut** — only `Front`.

At the start and the end of the run the output of the channel is set to 0. The output switch acts on all channels.

## Returns

- **Voltage** in V, **Current** in A — measured at the channel.
- **Voltage, set** in V, **Current, set** in A — the voltage level and current limit read back from the instrument.

## Commands

In Instrument Control the driver offers `reset`, `set_voltage_output`, `set_current_output`, `set_outputs_enabled`,
`get_voltage_output` and `get_measurement`. The VirtualBench has no identification command.
