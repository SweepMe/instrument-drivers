# SMU HP 4142B

This driver sources a voltage or a current with one SMU channel of the HP 4142B modular DC source/monitor and
measures current and voltage at each point, over GPIB.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one driver instance per channel; several instances can share the GPIB port.
- At run start the first instance on the port reads the identification, resets the instrument (`*RST`), clears the
  buffer and sets the output format `FMT 2` (values without status characters).
- In configure the channel is switched on (`CN`), the source is set to 0 with the compliance, and the averaging is
  set. `CN` resets parameters of the channel, so it is sent first.
- Each point sources the sweep value, then requests the current and the voltage measurement and reads both values.
- When the output is switched off, the channel is switched off (`CL`); when leaving the branch it is set to zero
  output (`IN`).

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity.
- **Channel**: `CH1` to `CH6`.
- **RouteOut**: `Rear` only.
- **Range**: current range when sourcing a current: `Auto`, or a limited auto range from `1 pA limited auto` to
  `1 A limited auto`. The voltage range is always auto range.
- **Compliance**: the current compliance in A when sourcing a voltage, the voltage compliance in V when sourcing a
  current. It is set in configure.
- **Average**: number of samples averaged per measurement (`AV`).

---

### Measurement Output:

- **Voltage**: voltage in V.
- **Current**: current in A.

---

### Known limitations:

- The measure ranges are always auto range.
- No integration time setting.
