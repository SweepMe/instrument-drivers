# SMU Agilent 415x

This driver sources and measures with the SMU and VSU channels of the Agilent 4155 and 4156 parameter analyzers. It
uses the FLEX command set, which has shorter commands than the SCPI command set, and reads the data in ASCII format.

---

### Requirements:

- GPIB connection to the instrument.
- SMU module version 2022-04-04 or higher.

---

### Usage:

- At run start the driver resets the instrument once for all channels on the same port, switches to the FLEX user
  mode, clears the output buffer, switches auto-zero off for faster measurements and sets the ASCII data format with
  header, in which a sweep returns the primary sweep source data with the measurement data.
- Each channel is a module of its own; several channels of one instrument share the port.
- Each point sources the sweep value and runs a spot measurement of current and voltage.
- When the output is switched off, the output switch of the channel is opened.

#### List sweep

- Set the sweep value of one channel to **List sweep**; the instrument then runs a staircase sweep with this channel
  as the sweep source.
- All other channels in the same branch keep their sweep value as a constant source during the sweep and take part in
  the measurement. Their measured values are returned as lists, together with their constant sweep value repeated for
  each point.
- The driver waits up to 120 s for the sweep to finish.

#### VSU channels

VSU channels (voltage source units) can only source a voltage; they do not measure. The compliance is ignored, the
returned voltage is the set voltage and the returned current is NaN.

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity. VSU channels only source a voltage.
- **Channel**: `CH1` to `CH6` (SMU1 to SMU6, CH5 and CH6 in the 41501A/B expander), `VSU1` or `VSU2`.
- **RouteOut**: `Rear`.
- **Speed**: the integration time selection, `Fast` (short, 640 µs), `Medium` (1 PLC) or `Slow` (long, 320 ms).
- **Compliance**: the current compliance in A when sourcing a voltage, the voltage compliance in V when sourcing a
  current.
- **Average**: the number of samples averaged per measurement.
- **Range**: the current range: `Auto`, a limited auto range (the lowest range the auto range uses) or a fixed range,
  each from 10 pA to 1 A. 10 pA and 100 pA need the 4156B, 1 A needs a high power SMU.
- **RangeVoltage**: the voltage range: `Auto`, a limited auto range or a fixed range, each from 0.2 V to 200 V. 0.2 V
  is only for a VMU in differential mode, 40 V and 100 V for SMUs, 200 V only for a high power SMU.
- List sweep: start, end, step width or number of points (linear or logarithmic) and dual sweep (forward and
  backward). The hold time and delay time are not used.

---

### Measurement Output:

- **Voltage** in V
- **Current** in A

Readings above 1e37 (overflow or invalid data) are returned as NaN.

---

### Known limitations:

- The data is read in ASCII format; the binary REAL64 format could be faster, but is not implemented.
- A limited auto current range of 10 pA or 100 pA raises an error on other models than the 4156B; the fixed ranges of
  10 pA and 100 pA are not checked.
- In a list sweep the start, end and compliance values are sent with three decimals, so a compliance below 0.5 mA is
  sent as 0.
- With **Step width:**, the number of points is truncated to a whole number. A step width of zero needs equal start and
  end values.
- The hold time and delay time of the list sweep are not sent to the instrument.
