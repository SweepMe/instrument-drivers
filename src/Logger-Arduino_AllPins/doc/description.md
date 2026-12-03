# Arduino AllPins

This driver reads the given digital and analog pins of an Arduino.

## Requirements

- Before the first start, upload the sketch `Logger-Arduino_AllPins.ino` that comes with this driver to the Arduino,
  using the Arduino IDE.
- Connection via the COM port of the Arduino, 115200 baud.

## Parameters

- **Digital channels**: the digital pins, separated by commas, e.g. `2,3,4` or `D2, D3, D4`.
- **Analog channels**: the analog pins, separated by commas, e.g. `0,1,4` or `A0, A1, A4`.
- **Analog unit**:
  - `Volt`: the analog values are returned between 0 and 5 V, calculated from **Resolution in Bit**.
  - `Numerical`: the raw reading is returned, independent of the resolution and the voltage range of the board.
- **Resolution in Bit**: the resolution of the analog inputs; most Arduino boards have 10 bit (1024 steps).

Several modules can use the same Arduino; the startup message of the Arduino is read only once per port.

## Measurement Output

One variable per pin: `Digital <pin>` (0 or 1, no unit) for each digital pin, then `Analog <pin>` (V or no unit) for
each analog pin.

## Known limitations

- If you select pins that do not exist on your Arduino board, the driver still reads and returns a value. Check that
  the requested pins exist.
- The sketch skips the digital pins D0 and D1, which most boards use for the serial communication.
