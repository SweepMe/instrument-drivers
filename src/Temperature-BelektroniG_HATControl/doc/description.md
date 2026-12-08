# Temperature BelektroniG HAT Control

This driver controls a BelektroniG HAT Control heating and cooling temperature controller. It sweeps either the
temperature setpoint or the output in %, and reads the temperature at every measurement point or returns the
setpoint instead.

---

### Requirements:

- The controller must be connected via **COM**. The driver uses 9600 baud and the carriage return `\r` as
  terminator.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one Temperature module and select the serial port of the controller as **Port**.
- With **SweepMode** `Temperature`, the controller is switched to heat and cool (mode 3) when the module starts, and
  each sweep value is converted from the selected **TemperatureUnit** to °C and sent as setpoint. The driver waits
  0.5 s after each setpoint, as the controller needs that time.
- With **SweepMode** `Output in %`, the controller is switched to read only (mode 0), which is needed to set the
  output directly, and each sweep value is sent as output in %.
- With **SweepMode** `None`, the mode is kept as it is; the driver only measures (used by the **Get T** button).
- At the end, if **Zero power afterwards** is checked, the setpoint is set to 20 °C, the controller is switched to
  read only and the output is set to 0 %.

---

### Parameters:

- **SweepMode**: `None`, `Temperature` or `Output in %`.
- **TemperatureUnit**: `K`, `°C` or `°F`. The controller works in °C; the driver converts setpoints and readings.
- **Zero power afterwards**: return to 20 °C, read only and 0 % output when the module ends.
- **Measure Temperature**: measure the temperature at each point (`T1`). Unchecked in a temperature sweep, the driver
  returns the setpoint instead, which saves the time of the measurement.

---

### Measurement Output:

| Selection | Variable | Unit |
|---|---|---|
| **Measure Temperature** checked, or **SweepMode** not `Temperature` | **Temperature**: the measured temperature | selected unit |
| **Measure Temperature** unchecked and **SweepMode** `Temperature` | **Temperature, set**: the setpoint | selected unit |

If the controller answers something that is not a number, the driver returns `nan` and writes the reason to the
Debug widget (F2).

---

### Communication commands:

Usable from Instrument Control and pysweepme scripts: `get_identification`, `get_model`, `get_serialnumber`,
`get_mode`, `set_mode` (0 read only, 1 heat only, 2 cool only, 3 heat and cool), `get_temperature_C`,
`set_temperature_C`, `get_output`, `set_output` (-100 to 100 %), and the PID parameters `get_P`/`set_P`
(0 to 10 V/°C in steps of 0.1), `get_I`/`set_I` and `get_D`/`set_D` (0 to 65535 s). The PID parameters are not set
during a run; set them with these commands if the defaults of the controller do not fit.

---

### Known limitations:

- An output outside -100 to 100 % is refused with an error; earlier versions limited it silently.
- Setpoints are sent without writing them to the EEPROM of the controller (`s9`), so they are lost at power-off.
