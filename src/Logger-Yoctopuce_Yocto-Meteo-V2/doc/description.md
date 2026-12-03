# Logger Yoctopuce Yocto-Meteo-V2

This driver reads temperature, relative humidity and pressure of a Yoctopuce Yocto-Meteo-V2 module.

---

### Requirements:

- A Yocto-Meteo-V2 connected via USB. No driver installation is needed on Windows.
- The driver uses the Yoctopuce Python library, which is included in the driver.

---

### Usage:

- Press **Find ports** to list the connected modules by name and select one as port.
- Each measurement point reads the three sensors.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Temperature** in °C.
- **Humidity**: relative humidity in %.
- **Pressure** in mbar.

A value is NaN if its sensor is not online at that point.

---

### Known limitations:

- The run stops at the start if one of the three sensors is not online.
- **Find ports** lists every Yoctopuce module with a temperature sensor, not only Yocto-Meteo modules.
- The library is freed when the run ends and after **Find ports**. Several Yoctopuce drivers in one sequence share
  the library, so pressing **Find ports** during a run disconnects the others.

---

### Links:

- Yoctopuce Python library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
