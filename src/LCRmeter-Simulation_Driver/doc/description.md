# LCRmeter Simulation Driver

This driver simulates an LCR meter that measures a series resonant circuit (50 Ohm, 4 nH, 4 nF). It needs no
instrument and is meant for building and testing LCRmeter sequences, SweepMe! features and the Instrument Control
tool without hardware.

---

### Requirements:

- No instrument and no port. No further libraries are needed.

---

### Usage:

- Add the LCRmeter module and select this driver.
- Sweep the frequency (**Frequency in Hz**) or the bias (**Voltage bias in V**) with the sweep value, or keep them
  fixed with the fields below.
- With the list sweep of the module, each measurement point returns the whole frequency list in one call.

---

### Parameters:

- **Frequency**: measurement frequency in Hz, used when the frequency is not swept.
- **ValueTypeBias** / **ValueBias**: bias mode (`Voltage bias` or `Current bias`) and bias value. The bias scales the
  simulated R and X by 5 % per unit.
- **Average**: number of simulated readings averaged per point, at least 1.
- **Noise level**: relative noise of the readings as a fraction, e.g. `0.05` for ±5 %. `0` gives reproducible values.
- **ListSweepStart**, **ListSweepEnd**, **ListSweepStepPointsValue**: frequencies of the list sweep (linear, end value
  included).

---

### Measurement Output:

- **R**: resistance in Ohm, 50 Ohm plus 1 Ohm per kHz.
- **X**: reactance in Ohm of the 4 nH inductance and 4 nF capacitance in series.
- **Frequency**: measurement frequency in Hz.
- **Voltage bias**: the bias value.

---

### Communication commands:

`set_frequency`/`get_frequency`, `set_bias`/`get_bias`, `set_bias_mode`/`get_bias_mode`, `set_average`/`get_average`,
`set_noise_level`/`get_noise_level`, `get_resistance_and_reactance`, `measure_frequency_sweep`,
`get_identification` and `get_instrument_info`. They work without `configure`, so Instrument Control and pysweepme
scripts can call them directly.

`get_identification` returns a made-up answer in the form of `*IDN?`:
`Simulation,LCRmeter Simulation,SIM-0000,0.0.0-simulated`. `get_instrument_info` returns it parsed into
`manufacturer` (set as the fixed text `Simulation`), `model`, `serial_number` and `firmware_version`, the raw answer
as `identification`, a made-up `hardware_version` and `calibration` record (`date`, `due`, `count`, `note`), and the
simulated circuit in `other`. The values are marked as simulated, so they cannot be mistaken for a real instrument.
`get_instrument_info` needs pysweepme 1.6.1.8 or newer; the driver itself also loads with older versions.
