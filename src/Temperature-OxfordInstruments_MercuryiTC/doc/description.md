# Temperature Oxford Instruments Mercury iTC

This driver controls an Oxford Instruments Mercury iTC temperature controller with its SCPI command set. It sweeps
either the temperature setpoint of the control loop or the heater output in %, and reads the temperature and the
heater power at every measurement point.

---

### Requirements:

- The controller must be connected via **COM** (RS-232 or USB), **GPIB** or **TCPIP**. On COM, the driver uses
  9600 baud, 8N1 and the line feed `\n` as terminator.
- Settings on the controller:
  - set **Remote Lock** to off;
  - for RS-232 (Isobus), set **Remote Access** to `Isobus`;
  - set the protocol from `Legacy` to `SCPI`, if not already done.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one Temperature module and select the port of the controller as **Port**.
- At connect, the driver reads the identification and the board catalogue (`READ:SYS:CAT`) and uses the first
  temperature board (`...:TEMP`) and heater board (`...:HTR`) of the mother board.
- During the run, the front panel is locked softly (`SET:SYS:LOCK:SOFT`) and unlocked at the end.
- With **SweepMode** `Temperature`, the control loop is switched on and each sweep value is converted to K and sent as
  loop setpoint (`LOOP:TSET`). With `Output in %`, the loop is switched off and each sweep value is sent as heater
  output (`LOOP:HSET`).
- At the end, if **Zero power afterwards** is checked, the control loop is switched off and the heater output is set
  to 0 %. Otherwise the controller keeps the last setpoint.

---

### Parameters:

- **SweepMode**: `None`, `Temperature` or `Output in %`. With `None`, the driver only measures.
- **TemperatureUnit**: `K`, `°C` or `°F`. The controller works in K; the driver converts setpoints and readings.
- **Zero power afterwards**: switch the control loop off and the heater output to 0 % when the module ends.
- **Measure Temperature**: offered by the module; the driver reads the temperature at every point in any case.

---

### Measurement Output:

- **Temperature**: the temperature of the temperature board in the selected unit (`K`, `°C` or `°F`).
- **Power**: the power of the heater board in W, `nan` if the board answers `N/A`.

---

### Communication commands:

Usable from Instrument Control and pysweepme scripts: `get_identification`, `get_catalogue`, `set_lock`,
`get_temperature`, `set_temperature`, `set_temperature_loop`, `set_heater_loop`, `set_loop` (with `enable_loop` and
`disable_loop`), `set_ramp` (with `enable_ramp_rate` and `disable_ramp_rate`), `set_ramp_rate`, `get_power`,
`set_power`, `get_power_max`, `set_power_max`, `get_heater_resistance`, `set_heater_resistance`,
`get_heater_voltage_limit`, `set_heater_voltage_limit` and `calibrate_heater`. A command that the controller answers
with `INVALID` raises an error.

---

### Known limitations:

- Daughter boards (`DB...`) and auxiliary boards are not used; only the first temperature and heater board of the
  mother board are.
- The ramp of the control loop is not set by the driver; the controller keeps its own setting.
- The legacy (non-SCPI) protocol of older firmware is not supported.
