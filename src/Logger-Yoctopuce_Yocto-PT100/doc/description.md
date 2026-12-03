# Logger Yoctopuce Yocto-PT100

This driver reads the temperature of a Yoctopuce Yocto-PT100 module, a USB interface for a PT100 sensor.

---

### Requirements:

- A Yocto-PT100 connected via USB. No driver installation is needed on Windows.
- The driver uses the Yoctopuce Python library, which is included in the driver.

---

### Usage:

- Press **Find ports** to list the connected Yocto-PT100 modules by name and select one as port.
- Each measurement point reads the current temperature.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Temperature** in °C. NaN if the sensor is not online at that point.

---

### Known limitations:

- The run stops at the start if the sensor is not online.
- **Find ports** lists every Yoctopuce module with a temperature sensor, e.g. also a Yocto-Meteo-V2.
- The library is freed when the run ends and after **Find ports**. Several Yoctopuce drivers in one sequence share
  the library, so pressing **Find ports** during a run disconnects the others.

---

### Links:

- Yoctopuce Python library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
