# Temperature Linkam T95

This driver controls a Linkam heating and cooling stage through the Linkam T95 temperature controller. A new
setpoint is sent as the limit temperature of ramp 1 and the ramp is started; the stage temperature is read at every
measurement point.

---

### Requirements:

- The T95 must be connected via **COM** (RS-232 or a USB-to-serial adapter). The driver uses 19200 baud and the
  carriage return `\r` as terminator.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one Temperature module and select the serial port of the T95 as **Port**.
- At the start of the run, the driver requests the temperature once, as the controller expects `T` as first command.
- If **Rate** is not empty, the heating and cooling rate is set when the module starts.
- With **SweepMode** `Temperature`, each sweep value is converted from the selected **TemperatureUnit** to °C, sent
  as limit temperature (`L1`) and the ramp is started (`S`). With **Reach Temperature**, the module waits until the
  measured temperature stays within its accuracy range.
- At the end, if **Zero power afterwards** is checked, the stage is sent to 20 °C and the ramp is stopped (`E`).

---

### Parameters:

- **SweepMode**: `None` or `Temperature`. With `Temperature`, the sweep value is the setpoint in the selected unit.
- **TemperatureUnit**: `K`, `°C` or `°F`. The controller works in °C; the driver converts setpoints and readings.
- **Rate**: heating and cooling rate in °C/min, sent with two decimals (`R1`). Leave it empty to keep the rate set
  on the controller. The module labels the field in the selected unit, but the controller always takes °C/min.
- **Zero power afterwards**: go to 20 °C and stop the ramp when the module ends.
- **Measure Temperature**: offered by the module; the driver reads the temperature at every point in any case.

---

### Measurement Output:

- **Temperature**: the stage temperature in the selected unit (`K`, `°C` or `°F`), with a resolution of 0.1 °C.

---

### Communication commands:

Usable from Instrument Control and pysweepme scripts: `get_temperature_C`, `set_temperature_C` (limit and start in
one call), `set_limit`, `set_rate`, `set_start`, `set_stop`, `set_hold`, `set_heat`, `set_cool` and `get_status`.

---

### Known limitations:

- Only ramp 1 of the controller is used; ramp programs with several segments are not supported.
- The status, error and pump bytes of the `T` answer are read but not evaluated.
- `get_status` sends `SB1` and returns the answer as text; the status byte is also part of the `T` answer.
- The T95 has no identification command in the protocol used here, so the driver does not check the model.
