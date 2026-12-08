# Temperature Eurotherm 350x

This driver controls Eurotherm temperature controllers of the 350x series over a COM port, with the Modbus RTU or the
EI-Bisync protocol. It sets the temperature setpoint or the output power and reads back the process temperature and
the output power.

---

### Requirements:

- The controller is connected to a COM port, e.g. through an RS-232 or RS-485 adapter.
- The communication protocol and the address of the controller are set at the instrument.
- No further libraries are needed: `minimalmodbus` and `pyserial` ship with SweepMe!.

---

### Usage:

- Select the COM port and append the address of the controller:
  - Modbus: `COM1:3` for the address 3.
  - EI-Bisync: `COM1:EI3` for the address 3.
- The default port settings are 9600 baud, 8 data bits, no parity for Modbus and 9600 baud, 7 data bits, even parity
  for EI-Bisync; port properties set in the module override them.
- With the sweep mode **Temperature**, the controller is switched to automatic mode and the sweep value is the
  setpoint. With **Output in %**, it is switched to manual mode and the sweep value is the output power, limited to
  OutputLow and OutputHigh of the instrument. **None** leaves the mode as it is.

---

### Parameters:

- **Channel**: the loop of the controller, 1 or 2.
- **TemperatureUnit**: `°C`, `K` or `°F`. The instrument works in °C; the driver converts.
- **Rate**: setpoint ramp rate in temperature unit per minute, set during configure. Empty leaves it as it is.
- **OutputMax**: upper limit of the output power in % (at most 100), set during configure. Empty leaves it as it is.
- **ZeroPowerAfterSweep**: at the end, switch to manual mode, set OutputLow and the output to 0 %.
- **IdleTemperature**: setpoint written at the end of the sweep. Empty writes nothing.

---

### Measurement Output:

- **Temperature**: process temperature in the selected unit.
- **Output**: output power in %.

---

### Communication commands:

`get_process_temperature`, `get/set_setpoint_temperature` (°C), `get/set_setpoint_ramprate` (°C per minute),
`get_output`/`set_output`, `get/set_output_high`, `get/set_output_low` (%), `get/set_manual`, `set_automatic`,
`set_display`, `get_rampunit`, `get/set_resolution` and `get_decimalpoint_positions`. They act on the channel
selected in the GUI and need a connection.

---

### Known limitations:

- Modbus uses 19200 baud by default. The number of decimal places is read from the resolution register 21258.
- The setpoint ramp rate has one decimal place more than the process value.
- A **Rate** in °F is converted as `5/9 × (rate − 32)`, i.e. like a temperature and not like a temperature
  difference. Give the rate in °C or K to avoid this.
- `set_output` refuses values outside OutputLow to OutputHigh; in a sweep, values outside are limited to them.
