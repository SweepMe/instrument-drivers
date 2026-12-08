# Logger Yoctopuce Yocto-4-20mA-Rx

This driver reads the two 4 to 20 mA current loop inputs of a Yoctopuce Yocto-4-20mA-Rx module and can scale each
current to a custom quantity.

---

### Requirements:

- A Yocto-4-20mA-Rx connected via USB. No driver installation is needed on Windows.
- The driver uses the Yoctopuce Python library, which is included in the driver.

---

### Usage:

- Press **Find ports** to list the connected modules by name and select one as port.
- Select the inputs to read. When the module is configured, the zero level of an input is set if selected.
- Each measurement point reads the selected inputs.

---

### Parameters:

Per input 1 and 2:

- **Sensor1**, **Sensor2**: read the input.
- **Zero level at start 1**, **Zero level at start 2**: take the present value as zero for all further values
  (Yoctopuce `zeroAdjust`), when the module is configured.
- **Custom variable1**, **Custom variable2**: name of an additional variable with the scaled value. Empty for none.
- **Custom unit1**, **Custom unit2**: unit of the custom variable.
- **Factor1**, **Factor2** and **Offset1**, **Offset2**: scaling of the custom variable:
  `value = factor * (current - 4 mA) / 16 mA + offset`.

---

### Measurement Output:

Per selected input:

- **Current1**, **Current2** in mA.
- **Ratio1**, **Ratio2** in %: the position of the current in the range from 4 mA (0 %) to 20 mA (100 %).
- The custom variable, if a name is given.

All values of an input are NaN if the input is not online at that point.

---

### Known limitations:

- The run stops at the start if a selected input is not online.
- **Find ports** lists every Yoctopuce module with a generic sensor, e.g. also a Yocto-0-10V-Rx.
- The library is freed when the run ends and after **Find ports**. Several Yoctopuce drivers in one sequence share
  the library, so pressing **Find ports** during a run disconnects the others.

---

### Links:

- Yoctopuce Python library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
