# Temperature Scientific Instruments Model 9700

This driver controls and reads a Scientific Instruments Model 9700 temperature controller. It sets the temperature
setpoint of the control loop and returns the temperature of the selected channel in K.

---

### Requirements:

- The instrument must be connected via **GPIB** or **COM** (RS-232).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- For COM, the driver uses 9600 baud and `\r` (CR) as end-of-line character. Set the same on the instrument.

---

### Usage:

- At the start of the run, the driver queries the identification of the instrument.
- When the module is configured, the selected channel becomes the control sensor (`CSEN`) and is enabled
  (`CHEN <channel>,1`), the PID control type is set to normal (`CTYP 1`), and the control mode is set to Manual
  (`MODE 2`) if **SweepMode** is `Temperature`, else to Stop (`MODE 1`).
- With **SweepMode** `Temperature`, each sweep value is sent as setpoint in K (`SET <value>`). The Temperature module
  waits for the setpoint with its built-in reach function, which polls the temperature of the selected channel.
- For each measurement point the temperature of the selected channel is read (`T<channel>?`).
- At the end, the channel is disabled (`CHEN <channel>,0`), the idle temperature is set if one is given, and the
  control mode is set to Stop if **ZeroPowerAfterSweep** is checked.

---

### Parameters:

- **SweepMode**: `Temperature` uses the sweep value as setpoint in K; `None` only measures.
- **Channel**: `A` or `B`, the sensor that is measured and used for the control loop.
- **ZeroPowerAfterSweep**: Sets the control mode to Stop at the end.
- **IdleTemperature**: A setpoint in K that is set at the end; leave it empty to keep the last setpoint.
- **TemperatureUnit**: Only `K` is supported.

---

### Measurement Output:

- **Temperature** in K: the temperature of the selected channel.

---

### Known limitations:

- Only Kelvin is supported as temperature unit.
- The driver expects the reply to `T<channel>?` to start with a prefix of three characters before the value and
  cuts them off.
