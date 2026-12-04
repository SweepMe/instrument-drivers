# Logger (Keithley 740)

**Module**: Logger

## Description

Reads the temperature of one channel of a Keithley 740 system scanning thermometer over GPIB.

## Parameters

- **Channel**: the channel that is read, a whole number.
- **Unit**: K; the temperature is returned in kelvin.

## Returns

- **Temperature CH\<channel\>** in K, e.g. `Temperature CH1`.

## Known issues

The type of the temperature sensor and the unit cannot be selected yet; contributions are welcome.

## Commands

In Instrument Control the driver offers `select_channel` and `get_temperature`.
