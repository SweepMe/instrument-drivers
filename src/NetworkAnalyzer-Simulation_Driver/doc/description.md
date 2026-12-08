# NetworkAnalyzer Simulation Driver

This driver simulates a network analyzer that measures a passive device. It needs no instrument and is meant for
building and testing NetworkAnalyzer sequences, SweepMe! features and the Instrument Control tool without hardware.

---

### Requirements:

- No instrument. The ports `Port1` and `Port2` and the calibrations `Calibration1` to `Calibration3` are simulated;
  any of them can be selected. No further libraries are needed.

---

### Usage:

- Add the NetworkAnalyzer module and select this driver.
- Each measurement point returns one frequency sweep with one complex trace per S-parameter.

---

### Parameters:

- **Terminals**: comma-separated terminal numbers, e.g. `1,2`. Without **Sparameters**, the driver returns every
  combination (`S11`, `S12`, `S21`, `S22`).
- **Sparameters**: comma-separated S-parameters to return, e.g. `S21, S11`. Overrides **Terminals**.
- **SourcePower**: source power in dBm. A higher power lowers the noise of the traces. `No Noise` returns the clean
  traces for reproducible tests.
- **FrequencyStart**, **FrequencyEnd**: sweep range in Hz.
- **FrequencyStepPointsType** / **FrequencyStepPoints**: `Frequency step in Hz` takes the step in Hz (end value
  excluded); `Logarithmic points` takes the number of points, which are spaced linearly from start to end in this
  simulation.

---

### Measurement Output:

- **Frequency**: frequencies of the sweep in Hz.
- **S11**, **S21**, ... (one per selected S-parameter): complex wave ratio, magnitude between 0.05 and 0.95, with a
  phase that rolls off linearly over the sweep.

---

### Communication commands:

`set_frequency_range`/`get_frequency_range`, `set_source_power`/`get_source_power`, `set_noise`/`get_noise` and
`measure_s_parameter`, which returns frequency, magnitude in dB and phase in degrees of one S-parameter. They work
without `configure`, so Instrument Control and pysweepme scripts can call them directly.
