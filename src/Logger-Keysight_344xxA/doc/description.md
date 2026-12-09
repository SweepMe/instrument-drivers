# Logger Keysight 344xxA

This driver measures with the Keysight (Agilent, HP) 344xxA series of 6.5 digit digital multimeters:
voltage, current, resistance and, depending on the model, capacitance, temperature, frequency and
period. Models that support it can record a series of samples ("Digitizing" in Keysight's words).

---

### Requirements:

- The instrument must be connected via **GPIB**, **USB** or **TCPIP** (LAN), depending on the model and
  its options.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- The driver uses the communication commands of pysweepme and needs SweepMe! 1.6.1.5 or newer.

---

### Supported instruments:

- Tested with the 34401A, 34410A, 34411A and 34465A.
- Other models of the series that share the same SCPI commands, e.g. the 34460A, 34461A and 34470A,
  should work as well.
- The model is read from the identification at the start of the run. Settings the model does not
  support stop the run with a message: sampling on the 34401A, 34460A and 34461A, temperature and
  capacitance on the 34401A, thermocouples on the 34410A and 34411A, and NPLC values that are too
  small for the model.

---

### Usage:

- **Mode** selects the measurement function. The returned variable is named after the mode.
- Without **Sampling Mode**, each measurement point triggers one reading.
- With **Sampling Mode**, each measurement point records **Sample Count** samples, one every
  **Sampling Time in s**, and returns them together with a time axis. Sampling is available for
  `Voltage DC` and `Current DC` only. The driver checks whether the model can sample as fast as the
  selected NPLC and sampling time require. Depending on the licensed memory of the instrument, the
  number of samples it can store differs between models, so the sample count is not checked.
- At the start of the run the status registers and the error queue are cleared. At the end the
  display and the beeper are switched on again.

---

### Parameters:

- **Mode**: `Voltage DC`, `Voltage AC`, `Current DC`, `Current AC`, `2W-Resistance`,
  `4W-Resistance`, `Frequency`, `Period`, `Diode`, `Continuity`, `Capacitance` or `Temperature`.
- **Sampling Mode**: record a series of samples per measurement point.
  - **Sampling Time in s**: time between two samples.
  - **Sample Count**: number of samples per measurement point.
  - **Pre-Trigger Samples**: samples recorded before the trigger event (34411A, 34465A and 34470A
    only, otherwise 0).
- **Temperature Unit** and **Temperature Probe**: for the mode `Temperature` (RTD, thermistor or
  thermocouple, 2-wire or 4-wire).
- **NPLC**: integration time in power line cycles. The models that support a value are named next to
  it. NPLC can be set for DC voltage, DC current, resistance and temperature only.
- **Range**: `Auto`, `As is` to keep the range set on the instrument, or a fixed range of the mode.
  If a range below the lowest range of the 34401A is selected, the instrument uses its lowest range
  without an error.
- **Trigger Source**: `IMM` (immediate), `INT` (internal, on the level of the input signal) or `EXT`
  (external).
  - **Trigger Level** and **Trigger Slope**: for the trigger source `INT`.
- **Trigger Delay in s**: delay after the trigger. If the field is left empty, the instrument chooses
  the delay itself.
- **Auto-Zero**: `On`, `Once` or `Off`, for DC voltage, DC current, 2-wire resistance and
  temperature. Auto-zero can cause artifacts in sampling mode with fast settings and should be
  switched off then.
- **Display**: `Off` switches off the display during the measurement.
- **Beep**: `Off` switches off the beeper during the run.

---

### Returned values:

- Without sampling: the measured value of the selected mode, e.g. **Voltage DC** in V.
- With sampling: **Time** in s and the list of measured values of the selected mode.

---

### Limitations:

- Some invalid combinations of settings are not checked by the driver and are refused by the
  instrument.
