# Arduino DHTxx

This driver reads the humidity and the temperature of a DHT22 (or DHT11) sensor connected to an Arduino.

## Requirements

- Upload the sketch `Logger-Arduino_DHTxx.ino` that comes with this driver to your Arduino using the Arduino IDE
  (https://www.arduino.cc). You find it via the menu **Modules & Devices** -> **Configure** -> Logger-Arduino_DHTxx ->
  right-click on your activated version -> **Open folder**.
- Before you upload the sketch, install the Adafruit DHT library in the Arduino IDE. In some cases, you need to remove
  the files `DHT_U.h` and `DHT_U.cpp` from the DHT library.
- The sketch is configured for a DHT22. For a DHT11, change the variable `DHTTYPE` to 11 before the upload.
- Connect the sensor to pin `D2`.
- Install the Arduino driver that creates a COM port; check that the COM port appears in the Windows device manager.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Humidity | % | relative humidity |
| Temperature | C | temperature in °C |
