# Temperature FormFactor Velox

This driver controls the thermal chuck of FormFactor Velox wafer probers through the Velox Message Server. It sets
the chuck temperature, waits until the setpoint is reached and returns the measured temperature at every measurement
point.

---

### Requirements:

- The Velox software must be installed and running on the prober PC. Velox has to be started before the measurement.
- No additional Python packages have to be installed. The `velox` package ships with the driver in its `libraries`
  folder.

---

### Parameters:

- **Port**: Use `localhost` when SweepMe! runs on the same PC as Velox. For remote control via TCP/IP, enter the IP
  address of the Velox PC, either as a plain address `192.168.xxx.xxx` or with a specific socket as
  `IP:xxx.xxx.xxx.xxx; Port:xxxx`. The default socket is `1412`.
- **SweepMode**:
  - *Temperature*: sets the target temperature of the chuck and waits until the chuck reports "at temperature" or
    "hold ready".
  - *Ramping using Autonomous Assistant* and *Ramping using ReAlign*: ramp to the temperature while Velox re-adjusts
    probes and wafer. Velox asks for a polling interval of at least 5 s in these modes.
- **TemperatureUnit**: C (degree Celsius), F (degree Fahrenheit) or K (kelvin). Sequences saved with the labels
  °C and °F keep working.
- **Sensor**: the temperature sensor that is read: Main, PT100A or PT100B.
- **Reach temperature**: must be switched on. Without it, Velox would go to the next setpoint before the current one
  is reached, so the driver stops the run with a message.

At the start of the run, the standby (power save) mode of the chuck is switched off, if the station has one. At the
end, a pending heating or cooling process is stopped and the current temperature becomes the setpoint.

---

### Communication commands:

The driver offers these commands to pysweepme scripts and to the Instrument Control bench. The units are given as
Velox spells them: `C`, `F` or `K`.

- `get_identification()`: the version of the Velox software (`ReportSoftwareVersion`).
- `set_temperature_setpoint(temperature, unit)`: sets the target temperature and starts heating or cooling, without
  waiting (`SetHeaterTemp`).
- `get_target_temperature(unit)`: reads the target temperature (`GetTargetTemp`).
- `get_temperature(sensor, unit)`: measures the temperature with the sensor Main, PT100A or PT100B (`GetHeaterTemp`).
- `stop_heat_chuck()`: stops heating or cooling (`StopHeatChuck`).
- `get_chuck_status()`: the status byte of the chuck, 1 heating, 2 cooling, 4 at temperature, 8 hold ready, 16 hold
  move, 32 power save, 64 soaking, 128 intermediate (`ReadTemperatureChuckStatus`).
- `set_heater_standby(heater_standby)`: switches the standby mode on or off (`EnableHeaterStandby`).
- `start_automation_temperature(target_temperature)`, `stop_automation_temperature()`,
  `get_automation_temperature_status()`: ramping with the Autonomous Assistant.
- `start_realign_temperature(target_temperature)`, `stop_realign_temperature()`, `get_realign_temperature_status()`:
  ramping with ReAlign. The status readers answer 0 done, 1 running or 2 error, and the message of Velox.
- `is_temperature_reached()` and `stop_heating()` check and stop the temperature mode selected in the GUI.
