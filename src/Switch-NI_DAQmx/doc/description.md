# Switch (NI DAQmx)

**Module**: Switch

## Description

Sets and sweeps the voltage of an analog output (AO) channel of a National Instruments DAQ device through the
NI-DAQmx driver and the Python package [`nidaqmx`](https://nidaqmx-python.readthedocs.io/en/latest/).

## Requirements

- The NI-DAQmx software from National Instruments must be installed; it usually comes with the instrument.

## Usage

- Click "Find ports" and select the device by its product type and serial number.
- SweepMode `Voltage in V`: each sweep value is written to the analog output channel.

## Parameters

- **AO Channel** — the analog output channel, e.g. `ao0`.
- **Minimum voltage**, **Maximum voltage** — the expected voltage range in V; the device uses the next range that
  contains it. The minimum must be below the maximum.

At the end of the run the channel is set back to 0 V.

## Returns

- **Voltage** in V — the voltage that was set.

## Commands

In Instrument Control the driver offers `set_voltage`. It works once a run has configured the driver, which
creates the output task of the channel. NI-DAQmx has no identification command.
