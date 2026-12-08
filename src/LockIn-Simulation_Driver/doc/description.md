# LockIn Simulation Driver

This driver simulates a lock-in amplifier that measures a device with a resonance at 1 kHz (Lorentzian magnitude,
200 Hz bandwidth). It needs no instrument and is meant for building and testing LockIn sequences, SweepMe! features
and the Instrument Control tool without hardware.

---

### Requirements:

- No instrument and no port. No further libraries are needed.

---

### Usage:

- Add the LockIn module and select this driver.
- Choose with **SweepMode** whether the sweep value sets the reference frequency (**Frequency in Hz**) or the
  excitation amplitude (**Amplitude in V**). Otherwise the driver measures at 1 kHz and 1 V.

---

### Parameters:

- **SweepMode**: `None`, `Frequency in Hz` or `Amplitude in V`.
- **Noise level**: noise of the readings, ±noise level/2 in V on the magnitude and ±50 × noise level in degrees on
  the phase. `0` gives reproducible values.

---

### Measurement Output:

- **Magnitude**: in V, 10 % of the excitation amplitude at resonance.
- **Phase**: in °, from +180° below the resonance to -180° above it.
- **Frequency**: reference frequency in Hz.
- **X**, **Y**: in-phase and quadrature components in V.

---

### Communication commands:

`set_frequency`/`get_frequency`, `set_amplitude`/`get_amplitude`, `set_noise_level`/`get_noise_level`,
`get_magnitude_and_phase`, `get_xy` and `measure_frequency_sweep`. They work without `configure`, so Instrument
Control and pysweepme scripts can call them directly.
