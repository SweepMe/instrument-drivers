# PyroScience FireSting-O2

Logger driver for PyroScience oxygen meters with firmware < 4.0 (FireStingO2 and Piccolo). It reads up to four
channels and returns oxygen, phase, temperature, pressure, humidity, signal and the channel settings.

## Requirements

- Connection via COM. The driver uses the package `FireSting3.py`, which comes with the driver and opens the port.
- Devices with firmware 4.0 or later are not supported.

## Parameters

- **Channel 1** to **Channel 4**: measure this channel. For devices with one or two channels, deselect the others.
- For each selected channel:
  - **Name**: prefix of the variables of the channel.
  - **Intensity in %**: LED intensity, rounded to 10, 15, 20, 30, 40, 60, 80 or 100.
  - **Measure time in ms**: rounded to 1 to 200.
  - **Frequency in Hz**: modulation frequency, rounded to 1 to 32000.
  - **Ampflification**: rounded to 80, 200 or 400.
  - **Temperature in °C**, **Pressure in bar**, **Salinity in g/L**: values for the compensation. `nan` as pressure is
    sent as -1.

## Measurement output

For each selected channel, 20 variables named `<Name> <key>`:

| Key | Unit |
|---|---|
| time | s |
| dPhi | deg |
| status | |
| umolar | uM |
| mbar | mbar |
| airSat | % |
| percentO2 | % |
| pressure | mbar |
| sample_temperature | °C |
| humidity | %RH |
| signal_intensity | mV |
| ambient_light | mV |
| device_temperature | °C |
| led_intensity | % |
| measure_time | ms |
| amplification | |
| frequency | Hz |
| temperature_setting | °C |
| salinity_setting | g/L |
| pressure_setting | mbar |

## Contribution

We like to thank TU Dresden/Toni Bärschneider for providing the initial version of this driver, and PyroScience GmbH
for providing the package `FireSting3.py`.
