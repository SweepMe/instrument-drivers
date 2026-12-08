# Logger Yoctopuce Yocto-0-10V-Rx

This driver reads the two 0 to 10 V inputs of a Yoctopuce Yocto-0-10V-Rx module.

---

### Requirements:

- A Yocto-0-10V-Rx connected via USB. No driver installation is needed on Windows.
- The driver uses the Yoctopuce Python library, which is included in the driver.

---

### Usage:

- Press **Find ports** to list the connected modules by name and select one as port.
- Select the inputs to read; each measurement point reads them.

---

### Parameters:

- **Sensor1**, **Sensor2**: read input 1 or 2.

---

### Measurement Output:

- **Voltage1**, **Voltage2** in V, for each selected input. NaN if the input is not online at that point.

---

### Known limitations:

- The run stops at the start if a selected input is not online.
- No zero adjustment is done, although earlier versions of the description said so.
- **Find ports** lists every Yoctopuce module with a generic sensor, e.g. also a Yocto-4-20mA-Rx.
- The library is freed when the run ends and after **Find ports**. Several Yoctopuce drivers in one sequence share
  the library, so pressing **Find ports** during a run disconnects the others.

---

### Links:

- Yoctopuce Python library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
