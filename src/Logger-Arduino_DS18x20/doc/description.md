# Arduino DS18x20

This driver reads one or several temperature sensors of the DS18x20 family connected to an Arduino.

## Requirements

- Before the first measurement, upload the sketch `Logger-Arduino_DS18x20.ino` that comes with this driver to the
  Arduino using the Arduino IDE. Install the libraries `OneWire.h` and `DallasTemperature.h` with the library manager
  of the Arduino IDE first.
- Connect the data wire of the sensors to the readout pin `D2`. Typically, a 4.7 kOhm resistor is needed between +5 V
  and the readout pin. The parasite mode, in which Vdd is powered from the data line via the resistor, is not
  recommended.
- Several sensors can be connected to the same pin `D2`. With many sensors, 100 Ohm resistors in the data line of each
  sensor can prevent cross-talk. The sensors are always found and enumerated in the same order, given by their unique
  IDs. To get a list of all addresses, send the command `Addresses?` with the serial monitor of the Arduino IDE.
- Connection via the COM port of the Arduino, 9600 baud.

## Parameters

- **Unit**: `°C`, `°F` or `K`.
- **Connected sensors**: the number of connected sensors. At the start of the run, the driver checks that the Arduino
  finds this number of sensors.
- **Resolution in bit**: 9 to 12 bit.
- **Variable names**: comma-separated names, one per sensor. Leave the field empty to use `Temperature 1`,
  `Temperature 2`, ...
- **Wait for conversion**: off by default to speed up the readings: the Arduino triggers new conversions continuously
  and returns the last known value. Switch it on to trigger a new conversion with each reading.

## Measurement Output

One variable per sensor, named after **Variable names**, in the selected **Unit**.
