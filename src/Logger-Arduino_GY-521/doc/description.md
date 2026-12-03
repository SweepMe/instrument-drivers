# Arduino GY-521

This driver reads a GY-521 (MPU-6050) accelerometer and gyroscope board connected to an Arduino.

## Requirements

- Upload the sketch `Logger-Arduino_GY-521.ino` that comes with this driver to your Arduino using the Arduino IDE
  (https://www.arduino.cc). You find it via the menu **Modules & Devices** -> **Configure** -> Logger-Arduino_GY-521 ->
  right-click on your activated version -> **Open folder**.
- Install the Arduino driver that creates a COM port; check that the COM port appears in the Windows device manager.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Acc x, Acc y, Acc z | | raw acceleration values of the three axes |
| Temperature | | temperature of the sensor in °C |
| Gyr x, Gyr y, Gyr z | | raw rotation rates of the three axes |

## Contribution

The Arduino sketch is based on a code snippet by Michael Schoeffler (http://www.mschoeffler.de). We like to thank him
for kindly providing his example.
