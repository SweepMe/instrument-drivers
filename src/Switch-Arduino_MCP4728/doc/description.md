# Switch Arduino MCP4728

This driver sets the output voltages of MCP4728 boards (four 12-bit DAC outputs each) that are connected via I²C to
an Arduino. It converts the sweep value into a 12-bit DAC code and sends it over the serial port to the Arduino
firmware, which writes it to the selected board. Up to eight boards can be driven together.

---

### Requirements:

- An Arduino running the firmware `Switch-Arduino_MCP4728.ino` from the driver folder. Upload it with the Arduino IDE
  after installing the Arduino library `Adafruit_MCP4728`.
- The Arduino is connected via a **COM** port. The driver sets the baudrate to 115200 and the terminator to `\n`.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- Each MCP4728 board on the I²C bus needs its own address 0x60 to 0x67. You can check the address of a board with an
  [I²C scanner](https://playground.arduino.cc/Main/I2cScanner/). To use several boards, change their addresses as
  described [here](https://github.com/jknipper/mcp4728_program_address).

---

### Usage:

- At the start of a run, the driver waits up to 5 s for the start message `Ready` of the Arduino, which restarts when
  the port is opened. Several driver instances on the same port wait only once.
- When the driver is configured, it selects the board (with a single **I2C Address**) and sets the voltage reference
  and the gain.
- **Channel** `0` to `3`: the sweep value is one number, a voltage in V or an output in % depending on **SweepMode**.
- **Channel** `all`: the sweep value is one text with a value for every pin of every board, separated by colons, e.g.
  `1.0:2.5:0:4.2` for one board. The values are taken board by board in the order of **I2C Address**, and pins 0 to 3
  within a board. A comma inside the text is taken as decimal separator. The driver checks the number of values and
  converts all of them before it sends the first one.
- The DAC code is `int(4095 / maximum voltage * voltage)` for **Voltage in V** and `int(output / 100 * 4095)` for
  **Output in %**, i.e. truncated to the next lower code. The maximum voltage is the voltage reference.
- At the end of the measurement, the driver sets the used outputs to 0 V: the selected pin, or with **Channel** `all`
  all pins of all boards.

---

### Parameters:

- **Channel**: the pin `0` to `3` to set, or `all` to set all four pins of every board in **I2C Address**.
- **I2C Address**: the address of the board as integer `0` to `7`, standing for 0x60 to 0x67. For several boards, a
  comma-separated list such as `0, 1, 2`, together with **Channel** `all`.
- **SweepMode**: `Voltage in V` sets the output voltage, `Output in %` the output in percent of the maximum voltage.
- **Voltage reference**:
  - `Internal 2.048 V`: internal reference with gain 1, maximum voltage 2.048 V.
  - `Internal 4.096 V`: internal reference with gain 2, maximum voltage 4.096 V.
  - `External`: the supply voltage VDD of the board is the reference, e.g. the 5 V or 3.3 V output of the Arduino.
- **External voltage in V**: the voltage of the external reference, used only with **Voltage reference** `External`
  to convert a voltage into the DAC code. It must be above 0 V with **SweepMode** `Voltage in V`.

---

### Measurement Output:

| Channel | Variables | Unit |
|---|---|---|
| `0` to `3` | `Channel<pin>`, e.g. `Channel2` | V or %, by **SweepMode** |
| `all` | `Channel0` to `Channel<4 × number of boards - 1>`, counted over all boards | V or %, by **SweepMode** |

The values are the sweep values as requested, not the voltages of the truncated DAC codes.

---

### Known limitations:

- The maximum DAC code 4095 is refused: an output of 100 % or a voltage equal to the voltage reference raises an error,
  so the highest output is 4094/4095 of the reference. The firmware accepts 4095; the driver keeps the limit of its
  earlier versions.
- With several I²C addresses and a single **Channel** `0` to `3`, the driver selects no board at all, so the firmware
  writes to a board that was never initialized. Use a single address with a single channel.
- Several single-channel driver instances on one port must use the same **I2C Address**: each instance selects its
  board only when it is configured, so all of them write to the board that was selected last.
- With **Channel** `all`, a board that does not answer stops the run after the boards before it have already been set.
- With **Voltage reference** `External`, the driver sends no gain; the firmware keeps the gain set last (1 after the
  Arduino started).
- The driver does not check the start message of the Arduino, and the firmware has no identification command, so the
  driver cannot tell whether the right firmware is running. A wrong firmware shows up as an unexpected answer to the
  first command.
