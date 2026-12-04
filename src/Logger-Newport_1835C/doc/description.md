# Logger Newport 1835-C

This driver reads the optical power of a Newport 1835-C optical power meter.

---

### Requirements:

- A Newport 1835-C connected via **COM** (RS-232, 9600 baud) or **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At run start the echo of the COM interface is switched off, the instrument and detector information is written to
  the debug log, and the instrument is set to automatic range and DC continuous mode and started.
- Each measurement point requests a reading and reads it.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Intensity** in W, as the reading of the instrument. The unit is W only if the instrument is set to W.

---

### Known limitations:

- The units, the wavelength and the attenuator are only logged, not set; set them on the instrument.
- Some information queries are sent with an extra line feed, as in earlier versions.
