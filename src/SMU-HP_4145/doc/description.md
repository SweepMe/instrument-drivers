# SMU HP 4145

This driver sources a voltage or a current with one SMU channel of the HP 4145 semiconductor parameter analyzer and
measures current and voltage at each point. It uses the user mode (`US`) of the instrument over GPIB.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one driver instance per channel; several instances can share the GPIB port.
- At run start the first instance on the port reads the identification and sets user mode, clears the buffer and
  enables the data ready service request.
- In configure the integration time is set.
- Each point sources the sweep value with auto source range and the compliance, then reads current (`TI`) and voltage
  (`TV`).
- When the output is switched off, the source command is sent without arguments.

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity.
- **Channel**: `CH1` to `CH4`.
- **RouteOut**: `Rear` only.
- **Speed**: integration time `Fast` (0.1 PLC), `Medium` (1 PLC) or `Slow` (10 PLC).
- **Compliance**: the current compliance in A when sourcing a voltage, the voltage compliance in V when sourcing a
  current.

---

### Measurement Output:

- **Voltage**: voltage in V; `nan` on overflow.
- **Current**: current in A; `nan` on overflow.

---

### Known limitations:

- The source range is always auto range.
- The status letter of a reading (compliance, overflow) is not reported.
