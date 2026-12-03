# Arduino PulseCount

This driver counts pulses with an Arduino and returns their number and frequency.

## Requirements

- Upload the sketch `Logger-Arduino_PulseCount.ino` that comes with this driver to your Arduino using the Arduino IDE.
  It counts the falling edges at pin `D2`, which has the internal pull-up resistor switched on.
- Connection via the COM port of the Arduino, 57600 baud.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Count | | the number of pulses since the Arduino started |
| Frequency | Hz | the frequency calculated from the duration between the last two pulses |

## Known limitations

- Frequencies below 0.5 Hz cannot be measured: if there was no new pulse for 2 s, the frequency is 0.
- The frequency is 0 as long as fewer than two pulses were counted.
