# SpectrumAnalyzer Rohde&Schwarz FPC Series

This driver measures a spectrum with the spectrum analyzer function of a Rohde&Schwarz FPC1000 or FPC1500 and
returns the trace as frequency and power.

---

### Requirements:

- An FPC1000 or FPC1500 connected via **GPIB**, **TCPIP** (LAN) or **USBTMC**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the status is cleared and traces are transferred as binary 32-bit floats.
- When the module is configured, the spectrum application is selected in single sweep mode, the frequencies,
  bandwidths, attenuation and preamplifier are set and the start and stop frequency are read back.
- Each measurement point starts a single sweep, waits for it to end and reads trace 1.
- Sweeps longer than 15 s are refused; reduce the span or increase the bandwidths.

---

### Parameters:

- **Frequency label 1** / **Frequency value 1**: center frequency or min frequency in Hz (default: center 850 MHz).
- **Frequency label 2** / **Frequency value 2**: frequency span or max frequency in Hz (default: span 20 MHz). The
  instrument is set to the resulting center frequency and span; the returned frequencies are those it reports. A span
  of 0 Hz measures in the time domain.
- **Resolution bandwidth**, **Video bandwidth**: `Auto` or a fixed bandwidth from 1 Hz to 3 MHz.
- **Trace mode integration type** / **Trace mode integration**: sweep count from 1 to 999.
- **Attenuation**: `Auto` or 0 to 40 dB.
- **Preamplifier**: `On` or `Off`.

---

### Measurement Output:

- **Frequency** in Hz: the trace points spread evenly from the start to the stop frequency.
- **Power** in dBm of each trace point (the unit is labelled `dbm`, as in earlier versions).

---

### Known limitations:

- Sequences saved with versions before 2026-12 always measured at 850 MHz with 20 MHz span, whatever the frequency
  fields said. A sequence whose fields still hold the old defaults (center 5000 Hz, span 1000 Hz) keeps measuring at
  850 MHz with 20 MHz span; any other values are now sent to the instrument.
- The sweep count is checked but not sent, as it only works in the average trace mode.
- `0 dB` attenuation sets the automatic attenuation, like `Auto`.
- The frequencies of the trace points are calculated, not read from the instrument.
