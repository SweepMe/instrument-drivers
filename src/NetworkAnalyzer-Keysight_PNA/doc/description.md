# NetworkAnalyzer Keysight PNA

This driver measures S-parameters with the Keysight (formerly Agilent) PNA series of vector network analyzers. For each
measurement point, it starts one sweep per average and returns the frequencies and the complex data of every selected
S-parameter, transferred in binary 64-bit format.

---

### Requirements:

- The instrument must be connected via **GPIB**, **TCPIP** (VISA) or **USB** (USBTMC).
- No further libraries are needed. Communication is handled by the SweepMe! port manager; the port timeout is 20 s.
  Raise it in the port dialog if a sweep with averaging takes longer.

---

### Usage:

- At the start of a run, the driver clears the status registers (`*CLS`) and sets the binary data format (`:FORM:DATA
  REAL,64`, byte order `SWAP`).
- When the module is configured, the PNA is preset with `SYST:FPR`, which also deletes all measurements, traces and
  windows. Then one measurement per S-parameter is created, named `Meas` + S-parameter (e.g. `MeasS21`), and power, IF
  bandwidth, frequency sweep, display, averaging, trigger, calibration and correction are set. The sweep time is
  automatic and continuous sweeps are switched off.
- Per measurement point, one sweep per average is started with `:INIT1:IMM` and waited for with `*OPC?`. Then the
  frequencies (`CALC:X?`) and the corrected data of each measurement (`CALC1:DATA? SDATA`) are read.
- At the end, the errors in the error queue of the PNA are written to the Debug widget (F2), the PNA returns to
  continuous sweeps with the trigger source `IMM`, and the display is switched on again. If the configuration failed,
  the error queue is not read, so that a PNA that does not answer gives one error message only.

---

### Parameters:

- **Calibration**: `None` deactivates the active cal set of channel 1. The list offers the cal sets stored on the PNA
  (read with `:CSET:CAT?` when SweepMe! connects) and calibration files with the extension `.csa`, `.cst`, `.sta` or
  `.cal` in the public folder `CalibrationFiles`. A cal set is activated with `:SENS1:CORR:CSET:ACT '<name>', OFF`,
  keeping the stimulus settings; its name, description and creation date are written to the logbook of the measurement.
  A file is loaded with `:MMEM:LOAD '<path>'`, which needs a path the PNA can open.
- **Terminals**: comma separated port numbers, e.g. `1, 2`. If **S-parameters** is empty, all S-parameters between these
  ports are measured (`S11, S21, S12, S22` for `1, 2`). The source power and attenuation are set for each of these
  ports.
- **S-parameters**: comma separated S-parameters, e.g. `S11, S21`. If given, only these are measured.
- **Source power in dBm**: `Min`, `Max` or -95 to 25. The power of each port is set separately (`:SOUR1:POW<port>:COUPLE
  OFF`).
- **Source attenuation in dB**: `Auto` or 0 to 65.
- **Average**: number of sweeps that are averaged (sweep averaging), at least 1.
- **IF bandwidth in Hz**: 1 Hz to 15 MHz. The reduction of the IF bandwidth at low frequencies (IF bandwidth tracking)
  is switched off.
- **Correction**: `On` or `Off` switches the error correction of channel 1 and of the selected measurement.
- **Trigger source**: `Internal` starts each sweep from the driver (trigger source `MAN` of the PNA), `External` waits
  for the external trigger input, with **Trigger delay in s**.
- **Trigger delay in s**: delay after an external trigger. Only sent for `External`.
- **Start frequency in Hz** and **End frequency in Hz**: frequency range.
- Below them, the driver offers `Linear (points)` and `Logarithmic (points)` sweeps with the number of points, and
  `Linear (steps in Hz)` with the step width; the end frequency is then rounded up to a whole number of steps.
- **Update** (Display): whether the PNA application is shown and its display updated during the measurement. If on, the
  measurements are shown as traces in window 1 and the window is autoscaled after each measurement point.

---

### Measurement Output:

- **Frequency**: the frequencies of the sweep in Hz, as an array.
- One variable per S-parameter, e.g. **S11**, **S21**: the complex S-parameter (real and imaginary part) for each
  frequency, as an array without unit. The module adds real and imaginary part, phase and magnitude as selected under
  post processing.

SweepMe! writes the arrays to a separate file per measurement point.

---

### Known limitations:

- Only channel 1 and window 1 are used.
- The power slope is switched on with 0.1 dB/GHz at port 1, whatever ports are selected under **Terminals**.
- A sweep that takes longer than the port timeout (20 s) ends the run with a timeout error.
- The averaging status registers are read after each point, but their state is not evaluated.
