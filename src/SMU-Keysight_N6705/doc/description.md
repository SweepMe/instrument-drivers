# SMU Keysight N6705

This driver uses one output channel of the Keysight N6705 DC power analyzer as a source-measure unit: it sources a
voltage or a current, as a constant level or as a repeated pulse, and measures voltage and current at each point.

---

### Requirements:

- The instrument must be connected via **TCPIP** or **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- The features depend on the modules installed in the mainframe:
  - N678x modules monitor the voltage compliance at the 4-wire sense terminals and use a current limit instead of the
    overcurrent protection.
  - N6761A and N6762A modules measure voltage and current at the same time.
  - Option 1UA adds the 100 µA measurement range, option 2UA the 200 µA range.

---

### Usage:

- Add one driver instance per channel.
- At run start the instrument is reset (`*RST`), by every instance.
- In configure the driver reads the model of the module in the channel, sets the source to a fixed level with the
  compliance, sets the measurement ranges and the number of measurement points, and, with pulses, sets up a pulse as
  arbitrary waveform that repeats without end.
- Each point sources the sweep value, or, with pulses, aborts the waveform, sets the sweep value as the top level of
  the pulse and starts the waveform again. Then voltage and current are measured, and the questionable status
  register is read.

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity.
- **Channel**: `1` to `4`.
- **Compliance**: current compliance in A when sourcing a voltage (current limit of the N678x, else the current
  setting with overcurrent protection), overvoltage protection level in V when sourcing a current.
- **4wire**: sense the voltage at the external sense terminals when sourcing a voltage.
- **Speed**: number of measurement points per reading: `Fast` 390, `Medium` 3906, `Slow` 39060, meant as 0.1, 1 and
  10 power line cycles at 50 Hz.
- **Range**: current measurement range: `3.06 A`, `100 mA`, `200 µA` (option 2UA) or `100 µA` (option 1UA).
- **RangeVoltage**: voltage measurement range: `51 V` or `5.5 V`.
- **CheckPulse**: source pulses instead of a constant level.
- **PulseOnTime**: duration of the pulse top in s.
- **PulseOffTime**: time at the off level in s, half of it before and half after the pulse top.
- **PulseOffLevel**: off level of the pulse, in V or A.

---

### Measurement Output:

- **Voltage**: measured voltage in V.
- **Current**: measured current in A.
- **OVP**: whether the overvoltage protection has tripped.
- **OCP**: whether the overcurrent protection has tripped.

---

### Known limitations:

- The numbers of measurement points are fixed for 50 Hz; the integration time they give depends on the sample period
  of the module, and at 60 Hz they are not whole power line cycles.
- Every instance resets the instrument at run start, so channels of other drivers on the same instrument are reset
  too.
- The source range is not set; the instrument chooses it.
