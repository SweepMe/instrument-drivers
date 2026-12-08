# Logger Keithley 617

This driver reads one value per point from the Keithley 617 programmable electrometer: voltage, current, resistance,
charge, external feedback or V/I resistance. The built-in voltage source can be set as a fixed bias.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- In configure the driver sets the mode, trigger and range, optionally corrects the zero, sets zero correct and
  baseline suppression, the electrometer readings (`B0`), the display, disables the data store (`Q7`), sets the data
  format with prefix (`G0`), and sets the voltage source. Every command ends with `X`.
- The voltage source is rounded to steps of 50 mV. Its output is switched on (`O1`) when the value is not 0, else off
  (`O0`).
- With the trigger `Internal`, each point sends a trigger before reading. With `External`, each point only reads.
- The action `auto_zero` (zero check on, zero correct enabled, zero check off: `C1XZ1XC0X`) can be called from
  SweepMe! outside a run, e.g. from a control widget or the Condition module.

---

### Parameters:

- **Mode**: `Volts`, `Amps`, `Ohms`, `Coulombs`, `External feedback` or `V/I Ohms` (functions `F0` to `F5`).
- **Range**: the range command `R0` to `R14`. Its meaning depends on the mode:

  | Command | Volts | Amps | Ohms | Coulombs | External feedback | V/I Ohms |
  |---|---|---|---|---|---|---|
  | R0 | Auto | Auto | Auto | Auto | Auto | Auto |
  | R1 | 200 mV | 2 pA | 2 kOhm | 200 pC | 200 mV | |
  | R2 | 2 V | 20 pA | 20 kOhm | 2 nC | 2 V | |
  | R3 | 20 V | 200 pA | 200 kOhm | 20 nC | 20 V | |
  | R4 | 200 V | 2 nA | 2 MOhm | 20 nC | 200 V | |
  | R5 | 200 V | 20 nA | 20 MOhm | 20 nC | 200 V | |
  | R6 | 200 V | 200 nA | 200 MOhm | 20 nC | 200 V | |
  | R7 | 200 V | 2 µA | 2 GOhm | 20 nC | 200 V | |
  | R8 | 200 V | 20 µA | 20 GOhm | 20 nC | 200 V | |
  | R9 | 200 V | 200 µA | 200 GOhm | 20 nC | 200 V | |
  | R10 | 200 V | 2 mA | 200 GOhm | 20 nC | 200 V | |
  | R11 | 200 V | 20 mA | 200 GOhm | 20 nC | 200 V | |
  | R12 | Cancel | Cancel | Cancel | Cancel | Cancel | Cancel |

  `R13` and `R14` are offered as in earlier versions of the driver; the table above does not list them.
- **Voltage source in V**: the voltage of the built-in voltage source. 0 switches its output off.
- **Auto zero**: `On` corrects the zero in configure (`C1XZ1XC0X`).
- **Zero correct**: `Disabled` (`Z0`), `Enabled` or `As is`.
- **Baseline suppression**: `Disabled` (`N0`), `Enabled` (`N1`) or `As is`.
- **Display mode**: `Electrometer` (`D0`) or `Voltage source` (`D1`).
- **Trigger**: `Internal` (continuous, triggered by GET, `T2`) or `External` (continuous, triggered by the external
  trigger, `T6`).

---

### Measurement Output:

- One variable, depending on the mode: `Voltage` in V (Volts, External feedback), `Current` in A, `Resistance` in
  Ohm, `Charge` in C or `Resistance V/I` in Ohm.

---

### Known limitations:

- **Zero correct** `Enabled` sends nothing, so the instrument keeps its zero correct setting, as in earlier versions
  of the driver.
- The trigger is sent as the text `GET`, not as the GPIB Group Execute Trigger interface message.
- The trigger is sent in measure and the reading is read in call, so several instances of the driver on one port
  are not supported.
- A change of **Voltage source in V** during the run through the `{...}` parameter syntax sets the new voltage but
  does not switch the output on or off. A change of any other field during the run is not sent to the instrument.
- The voltage source is not switched off at the end of the run.
