# Yoctopuce Yocto-MaxiPowerRelay

Switches one of the five relays of a Yoctopuce Yocto-MaxiPowerRelay USB module on or off with the sweep values.

## Requirements

- The module is connected via USB. The Yoctopuce Python library is included in the driver.
- The **Port** field lists the connected modules with relays by their logical name or serial number.

## Parameters

- **SweepMode**: `State`. A sweep value of 1 or above switches the relay on (state B), a value below 1 switches it
  off (state A). Numbers, booleans and strings that can be converted to a number are accepted; any other value stops
  the run with an error.
- **Channel**: the relay, `1` to `5`.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| State1, State2, ... | | the state set for the selected **Channel**: 1 (on) or 0 (off) |

## Notes

- The relay is switched off at the start and at the end of the run.
- The run stops with an error if the relay is not online.
- Library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
