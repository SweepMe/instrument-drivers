# Switch Thorlabs DC2200

This driver controls the Thorlabs DC2200 high-power LED driver in constant current mode, internal modulation mode, or
external modulation mode. The sweep value is the LED current in constant current mode or the modulation frequency in
internal modulation mode. For each measurement point, the LED current and voltage and optionally the LED head
temperature are measured.

---

### Requirements:

- The instrument must be connected via **USB** (USBTMC). A VISA runtime, e.g. NI-VISA, must be installed.
- No further libraries are needed. Communication is handled by the SweepMe! port manager with plain SCPI commands. The
  Thorlabs `TLDC2200` DLL is not used.
- The interlock of the DC2200 must be closed, otherwise the run is stopped at start.

---

### Usage:

- Add one driver instance. Only one of the two LED terminals can be active at the same time.
- At run start, the driver switches off the LED output if it is on, e.g. because it was switched on at the front panel,
  since the DC2200 does not accept most settings while the output is on. Then it checks the interlock and the LED head
  at the selected terminal. If no head is detected, a warning is shown and the run continues. If the head has an onboard
  info memory, its maximum current is used as **Current limit in A** or the entered value is checked against it.
- When the sequencer enters the driver, the LED output is switched off, then the terminal, operating mode, current
  limit and mode settings are set. In constant current mode, the current setpoint is reset to 0 A before the output
  is switched on.
- At each measurement point, LED current and voltage are measured with `MEAS:CURR?` and `MEAS:VOLT?`.
- At the end of the branch, the LED output is switched off.

---

### Parameters:

- **SweepMode**: depends on **Operating mode**.
  - `Constant current`: `Current in A`. The value must be between 0 and **Current limit in A**.
  - `Internal modulation`: `Frequency in Hz` or `None`.
  - `External modulation`: `None`. The LED current is set by the signal at the modulation input.
- **Terminal**: `LED1 (10 A)` is the 12-pin connector, `LED2 (2 A)` the 4-pin connector.
- **Operating mode**: `Constant current`, `Internal modulation`, or `External modulation`.
- **Current limit in A**: upper limit of the LED current. The default `Head maximum` uses the maximum current stored in
  the onboard info memory of the LED head. Enter a number to set a lower limit; it must not exceed the maximum of the
  head. Heads without info memory (custom heads) need a number. In internal and external modulation mode, the limit is
  the current that corresponds to 100 % brightness.
- **Modulation frequency in Hz**: fixed modulation frequency, default `1000`. Only shown in internal modulation mode if
  **SweepMode** is `None`.
- **Brightness high in %**: maximum brightness of the internal modulation in % of the current limit, default `100`.
  Only shown in internal modulation mode.
- **Brightness low in %**: minimum brightness of the internal modulation in % of the current limit, default `0`. Only
  shown in internal modulation mode.
- **Modulation shape**: `Sine`, `Square`, or `Triangle`. Only shown in internal modulation mode.
- **Measure head temperature**: if checked, the LED head temperature is measured and returned as an additional
  variable.

---

### Measurement Output:

- **LED current**: measured LED current in A
- **LED voltage**: measured LED voltage in V
- **LED temperature**: measured LED head temperature in °C. Only returned if **Measure head temperature** is checked.
  If the head has no temperature sensor, a warning is shown and `nan` is returned.

---

### Known limitations:

- The operating modes constant brightness (`CB`), pulse width modulation (`PWM`), pulse (`PULS`), and TTL (`TTL`) are
  not supported by this driver. They would need the `SOUR:CBR`, `SOUR:PWM`, `SOUR:PULS`, and `SOUR:TTL` commands.
- In modulation mode, the manual does not specify whether `MEAS:CURR?` and `MEAS:VOLT?` return an instantaneous or an
  averaged value of the modulated signal.
- Heads without onboard info memory (custom heads) do not report their maximum current. The entered **Current limit in
  A** is then only checked against the maximum of the DC2200.
- Errors reported by the instrument, e.g. an out-of-range modulation frequency or brightness, stop the run with the
  error messages from `SYST:ERR?`.
