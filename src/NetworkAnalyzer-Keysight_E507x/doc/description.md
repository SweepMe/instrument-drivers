# NetworkAnalyzer Keysight E507x

This driver measures S-parameters with the Keysight (formerly Agilent) ENA network analyzers E5070 and E5071. For each
measurement point, it runs one frequency sweep (or one sweep per average) and returns the frequencies and the complex
data of every selected S-parameter.

---

### Requirements:

- The instrument must be connected via **GPIB**, **TCPIP** (VISA) or **USB** (USBTMC).
- No further libraries are needed. Communication is handled by the SweepMe! port manager; the port timeout is 10 s.

---

### Usage:

- At the start of a run, the driver clears the status registers (`*CLS`) and sets the ASCII data format (`:FORM:DATA
  ASC`).
- When the module is configured, the instrument is preset (`:SYST:PRES`), one trace per S-parameter is defined, and
  power, IF bandwidth, frequency sweep, display, averaging and trigger are set. The sweep time is automatic.
- Per measurement point, unless **Trigger source** is `Internal`, the averaging is restarted and one sweep per average
  is started and waited for. With `Internal`, the instrument sweeps continuously and the driver reads the latest data.
- The driver reads the frequencies of channel 1 (`:SENS1:FREQ:DATA?`) and the corrected data of each trace
  (`CALC<ch>:DATA:SDAT?`).
- At the end, sweeps are aborted, the instrument returns to continuous internal triggering and the display is switched
  on again. Errors in the error queue of the instrument are written to the Debug widget (F2) after the configuration and
  at the end of the run. If the configuration failed, the end of the run does not query the instrument, so that an
  instrument that does not answer gives one error message only.

---

### Parameters:

- **Terminals**: comma separated port numbers, e.g. `1, 2`. If **S-parameters** is empty, all S-parameters between these
  ports are measured (`S11, S21, S12, S22` for `1, 2`).
- **S-parameters**: comma separated S-parameters, e.g. `S11, S21`. If given, only these are measured.
- **Average**: number of sweeps that are averaged, at least 1.
- **Source power in dBm**: -55 to 10.
- **Source attenuation in dB**: 0 to 35.
- **IF bandwidth in Hz**: 10 Hz to 100 kHz.
- **Correction**: has no effect; the driver does not switch the correction.
- **Trigger source**: `Software` (bus trigger, `:TRIG:SOUR BUS`), `Internal` (continuous sweeps), `External` (external
  trigger input, with **Trigger delay in s**), `ManualSingle` (trigger by front panel key).
- **Trigger delay in s**: delay after an external trigger. Only sent for `External`.
- **Start frequency in Hz** and **End frequency in Hz**: frequency range.
- Below them, the driver offers `Linear (points)` or `Logarithmic (points)` sweeps, with the number of points in the
  field beside.
- **Update** (Display): whether the display of the instrument is updated during the measurement. If on, the traces are
  shown in window 1 and autoscaled after each measurement point.

---

### Measurement Output:

- **Frequency**: the frequencies of the sweep in Hz, as an array.
- One variable per S-parameter, e.g. **S11**, **S21**: the complex S-parameter (real and imaginary part) for each
  frequency, as an array without unit. The module adds real and imaginary part, phase and magnitude as selected under
  post processing.

SweepMe! writes the arrays to a separate file per measurement point.

---

### Known limitations:

- The **Calibration** field of the module has no effect: the driver loads no calibration file or calibration set.
  Calibrate the instrument and activate the calibration on the instrument itself.
- A channel of the E507x holds up to 16 traces. More S-parameters are spread over further channels, but the sweep
  settings are only sent to channel 1 and the source power to the last channel, so with more than 16 S-parameters the
  channels are not set up alike.
- With **Trigger source** other than `Internal`, a sweep that is not finished after the number of points times (0.01 s +
  1.5 / IF bandwidth) stops the run with a timeout error.
- Only the ASCII data format is used, which makes the transfer of many points slower than a binary transfer.
