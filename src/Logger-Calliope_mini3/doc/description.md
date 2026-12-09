# Calliope mini 3

**Module**: Logger

## Description

Reads the built-in sensors of the Calliope mini 3, a small microcontroller board used in schools, over its USB serial
port. No wiring is needed. Each measurement point returns:

- light level and sound level (the board's raw scale),
- temperature in °C,
- acceleration in x, y and z in mg,
- rotation (pitch and roll) in °,
- magnetic force in x, y and z in µT,
- whether button A and button B are pressed (`True` or `False`).

## Requirements

- The SweepMe! script must run on the Calliope mini. Open it in the online editor with
  [this link](https://makecode.calliope.cc/_E77YhDWRVcCk) and download it to the board from there. Alternatively,
  load the file `Calliope_script/mini-SendSensorData.hex` shipped with this driver into the Calliope online editor
  and program the board with it. `Calliope_script/mini-SendSensorData.py` is the same script as Python source.
- Close the Calliope online editor, or disconnect the Calliope mini in it, before a run. Otherwise the editor uses the
  serial port and the driver cannot read the answers.

## Usage

1. Connect the Calliope mini by USB and select its COM port in the Logger module.
2. Put the Logger module into a Loop module to read the sensors repeatedly. Use a Delay module to set the rate;
   reading every 1 s or every 0.1 s is usually enough.

## Parameters

The driver has no parameters besides the port (115200 baud).

## Returns

| Variable | Unit |
|---|---|
| Light level | |
| Sound level | |
| Temperature | °C |
| Acceleration x, Acceleration y, Acceleration z | mg |
| Rotation pitch, Rotation roll | ° |
| Magnetic force x, Magnetic force y, Magnetic force z | µT |
| Button A, Button B | |

## Commands

In Instrument Control the driver offers `get_sensor_values`, which reads all sensors and both buttons at once.

## Known issues

- If the board answers with something other than the 13 values of the SweepMe! script, the run stops with an error
  showing the answer. Check that the online editor is closed and that the SweepMe! script runs on the board.
