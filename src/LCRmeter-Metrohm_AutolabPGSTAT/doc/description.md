# Metrohm Autolab PGSTAT

LCRmeter driver for Metrohm Autolab potentiostats with a frequency response analyzer (FRA) module. It measures
resistance R and reactance X at one frequency per point and can sweep the frequency or the DC bias.

## Requirements

- Autolab SDK 2.1, installed to the standard path `C:\Program Files\Metrohm Autolab\Autolab SDK 2.1`. Download it
  from the [Metrohm homepage](https://www.metrohm.com/en/service/software-center/autolab-sdk.html).
- As of July 2024, the SDK version 2.1.7 might not work with older Autolab devices. Contact us at
  contact@sweep-me.net for help.
- Copy `LCRmeter-Metrohm_AutolabPGSTAT.ini` to the public `CustomFiles` folder of SweepMe!: Tools -> Modules &
  Devices -> right-click on the version number -> copy configuration file to public folder. In this file, set:
  - `sdk_path`: the folder of the SDK.
  - `adk_path`: the `Adk.x` file.
  - `hardware_setup_files`: the hardware setup file of each device, separated by commas. They are typically saved in
    `<SDK folder>\Hardware Setup Files`.
- Nova must be closed when the measurement starts.

## Parameters

- **Port**: the hardware setup files of the `.ini` file.
- **SweepMode**, **StepMode**: `Frequency in Hz` or `Voltage bias in V`, or `None`.
- **Frequency**: frequency in Hz.
- **ValueRMS**: amplitude of the sine in V.
- **ValueBias**: DC bias in V.
- **Integration**: bandwidth of the potentiostat: `Ultra High Speed`, `High Speed` or `High Stability`.
- **Range**: current range, `1000 A` to `1 pA`. A range that the device does not support raises an error.
- **Average**: minimum number of integration cycles, 1 to 16. The minimum integration time is 0.125 s.
- **Trigger**: only `Internal`.

## Measurement output

| Variable | Unit |
|---|---|
| R | Ohm |
| X | Ohm |
| Frequency | Hz |
| Voltage bias | V |

Frequency and voltage bias are the set values, not measured ones.

## Procedure

- At the start of the run, the cell is switched on and the FRA is switched on; the driver then waits 1 s.
- At the end of the run, the cell is switched off.
