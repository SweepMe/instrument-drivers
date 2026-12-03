# SMU HP 4141B

This driver sources a voltage or a current with one SMU channel of the HP 4141B DC source/monitor and measures
current and voltage at each point, over GPIB.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one driver instance per channel; several instances can share the GPIB port.
- At run start the first instance on the port reads the identification (`ID`), resets the instrument, clears the
  buffer and sets the output format.
- In configure the channel is switched on (`CN`) and the integration time is set. `CN` resets parameters of the
  channel, so it is sent first.
- Each point sources the sweep value with the compliance, then measures current and voltage.
- When leaving the branch the channel is set to zero output (`IN`).

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity.
- **Channel**: `CH1` to `CH4`.
- **RouteOut**: `Rear` only.
- **Speed**: integration time `Fast`, `Medium` or `Slow`.
- **Range**: current range when sourcing a current: `Auto`, or a limited auto range from `1 nA limited auto` to
  `100 mA limited auto`. The voltage range is always auto range.
- **Compliance**: the current compliance in A when sourcing a voltage, the voltage compliance in V when sourcing a
  current.
- **Average**: read, but not used by this driver.

---

### Measurement Output:

- **Voltage**: voltage in V.
- **Current**: current in A.

---

### Known limitations:

- Switching the output off sends `CL` without a channel number, as the 4141B does not accept one. This switches all
  channels off, also channels that should stay on in the next branch of the sequence.
- The reset command is sent as `*RST?`, as in earlier versions of the driver.
- The status characters of a reading (compliance, overflow) are not reported.
