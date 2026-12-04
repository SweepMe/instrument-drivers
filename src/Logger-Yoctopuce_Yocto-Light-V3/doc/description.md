# Logger Yoctopuce Yocto-Light-V3

This driver reads the light level of a Yoctopuce Yocto-Light-V3 module.

---

### Requirements:

- A Yocto-Light-V3 connected via USB. No driver installation is needed on Windows.
- The driver uses the Yoctopuce Python library, which is included in the driver.

---

### Usage:

- Press **Find ports** to list the connected modules by name and select one as port.
- The measure type is set when the module is configured; each measurement point reads the light level.

---

### Parameters:

- **Measure type**: spectral response or rate of the measurement, as offered by the sensor: `Human eye`,
  `Wide spectrum`, `Infrared`, `High rate` or `High energy`.

---

### Measurement Output:

- **Light level** as reported by the sensor, without unit. NaN if the sensor is not online at that point.

---

### Known limitations:

- The run stops at the start if the sensor is not online.
- The library is freed when the run ends and after **Find ports**. Several Yoctopuce drivers in one sequence share
  the library, so pressing **Find ports** during a run disconnects the others.

---

### Links:

- Yoctopuce Python library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
