# Temperature Thorlabs CLD101x

This driver controls the TEC temperature controller of the Thorlabs CLD101x compact laser diode and temperature
controllers. It sets the temperature setpoint as sweep value and measures the temperature at every measurement point.

---

### Requirements:

- The instrument must be connected via **USB** (USBTMC). The Thorlabs VISA driver or NI-VISA must be installed.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Supported instruments:

- CLD1010LP, CLD1011LP, CLD1015
- The driver checks that the identification string contains `CLD101` and stops with an error for any other device.
- For the TED4000 and ITC4000 series, use the `Temperature-Thorlabs_Series4000` driver.

---

### Usage:

- Add one Temperature module with this driver. To control the laser diode output of the same instrument, add a Switch
  module with the `Switch-Thorlabs_CLD101x` driver and select the same USB port.
- When entering the branch, the temperature unit is set, the TEC source function is set to temperature mode if
  needed, and the setpoint limits are read from the instrument. Then the TEC output is switched on.
- For each new sweep value, the temperature setpoint is sent and the driver waits for `*OPC?` for up to 10 s.
- The temperature is measured with `MEAS:TEMP?` at every measurement point.

---

### Parameters:

- **SweepMode**: `Temperature` sets the TEC temperature setpoint. `None` only measures the temperature.
- **TemperatureUnit**: `°C`, `°F`, or `K`. The unit is set at the instrument, so setpoint and measured temperature
  both use it.
- **ReachT**: Uses the reach temperature feature of the SweepMe! Temperature module.
- **IdleTemperature**: Temperature setpoint applied when leaving the branch. Leave empty to keep the last setpoint.
- **ZeroPowerAfterSweep**: Switches the TEC output off when leaving the branch. Otherwise the TEC keeps regulating.

---

### Measurement Output:

- **Temperature**: Measured temperature in the selected **TemperatureUnit**.

---

### Known limitations:

- The setpoint must lie within the temperature limits set at the instrument (`SOUR2:TEMP:LIM:UPP` and
  `SOUR2:TEMP:LIM:LOW`). The driver does not change these limits and stops the run if a setpoint is out of range.
- If the TEC is in current mode, the driver switches the TEC output off before changing to temperature mode, because
  the source function cannot be changed while the output is on.
- PID constants, thermistor parameters, and the temperature protection window are not set by the driver and are taken
  from the instrument as they are.

---

### Note on shared commands:

The TEC commands of the CLD101x (`SOURce2`, `OUTPut2`, `SENSe2`) are the same as those of the ITC4000 series, which
is covered by the `Temperature-Thorlabs_Series4000` driver. The only difference used here is the query of the
setpoint limits (`SOUR2:TEMP:LIM:UPP?` and `SOUR2:TEMP:LIM:LOW?`). Fixes to the TEC communication may apply to both
drivers.

---

### Related Drivers:

- `Switch-Thorlabs_CLD101x`: laser diode output of the same instrument.
- `Temperature-Thorlabs_Series4000`: TED4000 and ITC4000 series.
