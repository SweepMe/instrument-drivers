# Logger PC Gamepad

This driver reads buttons, triggers and sticks of a gamepad connected to the PC, for example to control a
measurement by hand or to log a joystick position.

---

### Requirements:

- A gamepad that supports XInput, e.g. an Xbox controller, connected via USB or wireless adapter.
- Windows; the driver uses the package XInput-Python, which is included in the driver.

---

### Usage:

- Press **Find ports** to list the indices (0 to 3) of the connected gamepads and select one as port.
- Each measurement point reads the state of the gamepad at that moment.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **A**, **B**, **X**, **Y**, **LB**, **RB**, **UP**, **DOWN**, **LEFT**, **RIGHT**: True while the button is pressed.
- **LT**, **RT**: position of the left and right trigger, 0 to 1.
- **SL x**, **SL y**, **SR x**, **SR y**: position of the left and right stick, -1 to 1.

---

### Known limitations:

- The buttons START, BACK and the stick buttons are not returned.
