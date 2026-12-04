# Thorlabs Series 4000

Temperature driver for the TEC of the Thorlabs Series 4000 controllers, e.g. TED4015 and ITC40xx. The LDC controllers
are not supported, as they do not control the temperature directly. The driver detects from the identification
whether a TED or an ITC is connected and uses the matching commands.

## Requirements

- Connection via USB (USBTMC) with a VISA runtime.

## Parameters

- **SweepMode**: `Temperature` sets the sweep value as temperature setpoint; `None` only measures.
- **TemperatureUnit**: `°C`, `°F` or `K`, set on the controller.
- **ReachT**: use the SweepMe! reach temperature feature, which measures the temperature until the target temperature
  is reached.
- **IdleTemperature**: temperature set at the end of the run; empty for no change.
- **ZeroPowerAfterSweep**: switch the TEC output off at the end of the run.

Setpoints outside the temperature limits of the controller (read at the start of the run and again when
the unit is changed with `set_temperature_unit`) are refused with an error.

## Measurement output

| Variable | Unit |
|---|---|
| Temperature | as selected in **TemperatureUnit** |

## Notes

- The controller sometimes does not answer the first command; the driver tries the identification up to four times.
- The driver has PID functions (constants, auto-tuning) for use with pysweepme; they are not used in a SweepMe! run.
