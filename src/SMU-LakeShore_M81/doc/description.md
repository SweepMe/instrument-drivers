# SMU module (VS-10 + CM-10) for LakeShore M81

- This driver implements a combined Source-Measure Unit (SMU) using a VS-10 voltage source module paired with a CM-10 current measurement module inside the LakeShore M81 Synchronous Source/Measure System.
- Please note: There is a dedicated SMU hardware-module available for the M81 called "SMU-10". This driver is not suitable for that device.

## Idea of this combined SMU driver
- Use this driver as a **shortcut**, if you want to measure relatively simple DC **IV-curves**.
- Advanced IV-curves with AC-voltage shapes and lock-in functionality can be created by combining the VS-10 Switch driver and the CM-10 Logger driver.

## Usage
1. Select the pair of source slot (S1..S3) and measure slot (M1..M3) in the field "Channel". The driver checks that a VS-10 is connected to the source slot and a CM-10 to the measure slot, and resets both modules to their power-on defaults at the start of a run.
2. Select the source of the sweep values. Only voltage can be swept, as the VS-10 is a voltage source.
3. Set the compliance (current protection of the VS-10 in A, greater than 0), the source voltage range ("RangeVoltage"), the current range of the CM-10 ("Range") and the integration speed (0.1, 1, 10 or 25 NPLC).
4. Optionally restrict the voltage output limits (between -10 V and 10 V, the low limit below the high one). The source starts at 0 V, so the limits must include 0 V. A sweep value outside the limits stops the run.

## Returned values
- **Voltage** in V: the source voltage (amplitude) read back from the VS-10, not a measured voltage.
- **Current** in A: the DC current measured by the CM-10. **+inf** indicates a range overload, **NaN** an invalid reading.

## Limitations
- Pulsed measurements and List sweeps are not available for the Lakeshore M81.

## Commands

In Instrument Control the driver offers the commands it uses in a run, acting on the source and measure slots selected
in the field "Channel": `get_identification`, `get_source_module_model`, `get_measure_module_model`, `preset_source`,
`preset_measure`, `set_ranging_source` (0 V for autorange), `set_amplitude` (refused outside the voltage output limits),
`set_dark_mode`, `set_voltage_limits`, `set_current_protection`, `set_output`, `set_range_measure` (0 A for
autorange), `set_nplc`, and the readers `get_current` and `get_voltage_setpoint`.
