# Thorlabs PM100

Logger driver for the Thorlabs PM100 optical power meters with a power sensor. It returns the measured power and the
correction wavelength.

## Models

PM100D, PM100A, PM100USB

## Requirements

- A VISA runtime for the communication via USBTMC.
- The power meter must be listed as "USB Test and Measurement Device (IVI)" in the Windows device manager.
- If the Thorlabs Optical Power Monitor (OPM) software is installed, it typically comes with a newer TLPM hardware
  driver. Switch back to the driver that supports VISA and USBTMC with the 'Driver Switcher' tool that is installed
  with OPM. A yellow triangle in OPM then indicates the VISA related driver.

## Parameters

- **Mode**: `Power in mW`, `Power in W` or `Power in dBm`. Only power sensors are supported.
- **Correction wavelength in nm**: wavelength for the power correction of the sensor. It can be changed during a run
  with the `{...}` parameter syntax. The driver checks that the power meter took over the value.
- **Averages**: number of readings averaged per measurement, 1 or higher.
- **Line frequency in Hz**: 50 or 60. The correct line frequency gives more accurate results.
- **Acceleration** (thermo sensor): switches the acceleration of a thermopile sensor on or off.
- **Time constant in s** (thermo sensor): time constant of the thermopile sensor, 0 to 63 s. The default 1.1 s must
  be adapted to the sensor.

## Measurement output

| Variable | Unit |
|---|---|
| Power | mW, W or dBm, as selected in **Mode** |
| Correction wavelength | nm |

## Procedure

- Initialize: reads the identification, sets the line frequency and checks that the sensor is a power sensor with
  a settable wavelength. The power meter is not reset, as thermo sensors need time after a reset until they return
  proper values.
- Configure: sets unit, mode, auto range, averages, correction wavelength and the thermo sensor options.
- Measure: reads the power.
- Deinitialize: switches the power meter back to local control if the VISA interface can send go-to-local;
  otherwise it writes a message to the Debug widget and the power meter stays in remote control.

## Known issues

- With thermo sensors and acceleration, the first readings can be larger than 1e37, which marks an improper
  measurement. The driver reads up to five times to get a valid value. If no reading is valid, it returns NaN and
  writes a message to the Debug widget.
- Do not clear the port of the PM100: the driver sets the port property `clear` to False, as clearing causes problems.
