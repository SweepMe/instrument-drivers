# Arduino Inputs

This driver reads the analog and digital inputs of an Arduino Nano with the Firmata protocol, using the library
pyFirmata.

## Requirements

- Upload the sketch `StandardFirmata` to the Arduino; the Arduino IDE has it under **File** -> **Examples** ->
  **Firmata**.
- Connection via the COM port of the Arduino.
- The library pyFirmata 1.1.0 comes with the driver.

## Parameters

- **Analog0** to **Analog7**: the analog pins to read.
- **Digital0** to **Digital13**: the digital pins to read.

## Measurement Output

One variable per selected pin, `Analog<pin>` and then `Digital<pin>`, without unit. Analog values are between 0 and 1.

## Known limitations

- The values are the last ones the board reported; directly after the start, a pin may still return no value.
- The reporting of the digital pins is not switched on.
- pyFirmata 1.1.0 uses `inspect.getargspec`, which Python 3.11 removed; the driver adds it for pyFirmata only.
