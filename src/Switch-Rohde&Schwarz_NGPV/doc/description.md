# Switch Rohde & Schwarz NGPV

This driver sets the output voltage of a **Rohde & Schwarz NGPV** series power supply over GPIB. The sweep value is
the voltage; the current limit, the current range and the output smoothing capacitor are set once at the start of a
run. The instrument answers no queries, so the driver returns the voltage it sent, not a measured one.

The NGPV series are 19" rack power supplies that were also sold with a housing as bench instruments, and both
versions were available without front panel controls for remote operation only. The series appears in the 1984
catalogue of Rohde & Schwarz and was still listed in 2004/2005, so it was in production for more than 20 years.

---

### Requirements:

- The instrument must be connected via **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Select the model of your instrument in **NGPV Model** first; the choices of **Current Mode** and the format of the
  values sent depend on it.
- At the start of a run, the driver sets the current range together with the output capacitor and then the current
  limit (**Compliance**). It then closes the output relay (command `C`).
- For each new sweep value, the driver sends the voltage, rounded to the resolution of the model.
- At the end of a run, the driver puts the instrument into standby (command `S`) and sends `GTL` to return it to
  local operation.

---

### Parameters:

- **NGPV Model**: `NGPV 8/10`, `NGPV 20/5`, `NGPV 20/10`, `NGPV 40/3`, `NGPV 40/5`, `NGPV 100/1`, `NGPV 100/2`,
  `NGPV 300/0.3` or `NGPV 300/0.6`.
- **Current Mode**: the low or the high current range of the selected model, e.g. `Low, 0-999mA` and
  `High, 0-9.99A` for the `NGPV 8/10`. The label names the largest current limit of the range.
- **SweepMode**: `Voltage in V`, the output voltage.
- **RouteOut**: `Front and Rear`, for information only; the instrument has no setting for it.
- **Compliance**: the current limit in A, default `0.01`. It must lie between 0 A and the largest value of the
  selected **Current Mode**, otherwise the run stops with a message before anything is sent.
- **Output Capacitor**: `Disabled` or `Enabled`, the smoothing capacitor at the output.

---

### Measurement Output:

- **requested Voltage**: the voltage in V as it was sent to the instrument, i.e. the sweep value rounded to the
  resolution of the model. It is not measured.

---

### Note on the number format:

![NGPV Front Panel](NGPV%20front%20panel.jpeg)

On the front panel, the levers of the mechanical counter (red box) preset a voltage and a current limit. Pressing
**ENTER** transfers them to the LED display (green box), which is the only source of the output values; the counter is
not read again afterwards. The analogue meters (blue box) show the actual output voltage and current. Values sent over
GPIB go to the same LED display.

The instrument takes a 4-digit number for the voltage and a 3-digit number for the current. It ignores decimal points,
commas and a milliampere "m", so the position of the decimal point is implied by the model and the current range.
The driver therefore formats both values per model and current range before sending them:

| Model | Voltage | Current, low range | Current, high range |
|---|---|---|---|
| `NGPV 8/10`, `NGPV 20/5`, `NGPV 20/10`, `NGPV 40/3`, `NGPV 40/5` | 2 decimals | 3 decimals (A) | 2 decimals (A) |
| `NGPV 100/1` | 1 decimal | 4 decimals (A) | 3 decimals (A) |
| `NGPV 100/2` | 1 decimal | 4 decimals (A) | 2 decimals (A) |
| `NGPV 300/0.3`, `NGPV 300/0.6` | 1 decimal | 4 decimals (A) | 3 decimals (A) |

---

### Known limitations:

- On all models but one, the largest voltage is one digit below the nominal voltage, e.g. 299.9 V for an NGPV 300,
  because the mechanical counter cannot be limited to the nominal value. The driver
  does not check the voltage: above the maximum, the instrument sets its output to 0 V and its display blinks.
- Negative voltages are not refused; they are sent with a minus sign, which the instrument is not documented to
  accept.
- A voltage with more digits than the model resolves is rounded, not refused, and **requested Voltage** shows the
  rounded value.
- `GTL` is sent as a text command at the end of a run; the instrument does not seem to return to local operation with
  it, so the front panel may stay locked until the GPIB bus releases remote mode.
- The instrument answers no queries: there is no identification, no read-back of the setpoints and no measurement of
  voltage or current.
