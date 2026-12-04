# MCC DAQ

Reads the analog inputs of Measurement Computing Corporation (MCC) DAQ devices, for example the USB-1608G series,
through the MCC Universal Library.

## Requirements

- The Universal Library (UL) of the MCC DAQ Software package must be installed. Download it from the
  [Digilent Reference](https://digilent.com/reference/software/universal-library/windows/start). Without it, "Find
  ports" and the run stop with an error naming the missing library.
- The Python wrapper `mcculw` is included with the driver.
- InstaCal is not needed: the driver ignores the InstaCal configuration and creates the device itself.

## Usage

- Press "Find ports" and select the device. A port reads `<device descriptor>_<unique id>`.
- On connect, the LED of the device flashes.
- Only board number 0 is used, i.e. one MCC device per sequence.

## Parameters

- **Analog input mode**: `Single-Ended` or `Differential`.
  - Single-Ended: the High pins (CH0H to CHXH) correspond to the analog channels 0 to X, the Low pins (CH0L to CHXL)
    to the following channels, starting at X+1.
  - Differential: the difference between the High and the Low pin of the same number (CH0H - CH0L) is measured.
- **Analog input channels**: comma-separated channel numbers, e.g. `0, 1`.
- **Analog input range**: bipolar input range `10 V`, `5 V`, `2 V` or `1 V`. The run stops if the device does not
  support the selected range.

## Measurement Output

One variable per selected channel, named `AI<channel>` (e.g. `AI0`, `AI1`), in V.

## Known limitations

- Only board number 0 is supported.
- Devices with a resolution up to 16 bit are read with `a_in`, devices with a higher resolution with `a_in_32`.
- Only the four bipolar ranges listed above are offered.
