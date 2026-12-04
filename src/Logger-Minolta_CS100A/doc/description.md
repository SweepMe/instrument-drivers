# Logger Minolta CS-100A

This driver reads luminance and chromaticity from a Minolta CS-100A chroma meter.

---

### Requirements:

- A Minolta CS-100A connected via **COM** (RS-232, 4800 baud, 7 data bits, even parity, 2 stop bits).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- The meter must be in remote mode:
  1. Switch the meter off.
  2. Switch it on while pressing the white button labelled "F".
  3. When a "C" appears on the display, the meter is ready.

---

### Usage:

- Each measurement point clears the port buffers and requests a measurement (`MES`). If the answer is incomplete, the
  request is repeated up to 5 times.
- A measurement takes 1 to 2 s.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Luminance** in cd/m^2.
- **CIEx** and **CIEy**: the CIE 1931 chromaticity coordinates.
- All three are NaN if no complete answer was received after 5 requests.

---

### Known limitations:

- The status field of the answer, e.g. an over-range code, is not evaluated.
