# Signal Keysight N6705

This driver uses one channel of the Keysight N6705 DC power analyzer as a voltage waveform generator. It sets up one
of the built-in arbitrary waveform shapes (sine, step, ramp, staircase, pulse, trapezoid, exponential), repeats it
continuously and measures voltage and current of the channel at every measurement point.

---

### Requirements:

- The instrument must be connected via **TCPIP** or **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one Signal module per channel; several channels can share one port.
- At run start the instrument is reset (`*RST`).
- In configure the driver sends the parameters of the selected waveform (`ARB:VOLTAGE:<shape>:...`, each followed by
  `*WAI`).
- When the module powers on, the channel is switched to voltage arbitrary mode (`VOLT:MODE ARB`,
  `ARB:FUNC:TYPE VOLT`), the shape is selected, the waveform repeats endlessly (`ARB:COUNT INF`) with immediate
  trigger (`TRIG:ARB:SOURCE IMM`), the output is switched on and the waveform is started (`INIT:TRAN`).
- With a sweep mode other than `None`, every new sweep value replaces the value field that the sweep mode names. The
  driver then aborts the waveform (`ABORT:TRAN`), sends all parameters of the waveform again and restarts it.
- At every measurement point voltage and current are measured (`MEAS:VOLT?`, `MEAS:CURR?`).
- When the module powers off, the output is switched off and the waveform is aborted.
- How the fields are combined into the waveform parameters:
  - **Sine**: frequency from period or frequency; amplitude and offset are taken directly or derived from high and
    low level.
  - **Step**: start time from the **DelayPhase** value in s, start level from the **OffsetLoLevel** value, end level
    from the **AmplitudeHiLevel** value (an amplitude is added to the start level).
  - **Ramp**, **Staircase**, **Pulse**, **Trapezoid**, **Exponential**: start time from the delay (a phase in deg is
    converted with the period), levels as for **Step**. Ramp and staircase take **RiseTime** as rise time and an
    end time of period - rise time - delay. Pulse takes the pulse width (or duty cycle of the period) as top time and
    an end time of period - pulse width - delay. Trapezoid takes **RiseTime**, the pulse width, **FallTime** and an
    end time of period - rise time - pulse width - fall time. Exponential takes **RiseTime** as its time.

---

### Parameters:

- **SweepMode**: `Period in s`, `Frequency in Hz`, `Amplitude in V`, `High level in V`, `Offset in V`,
  `Low level in V`, `Phase in deg`, `Delay in s`, `Duty cycle in %`, `Pulse width in s`, `RiseTime`, `FallTime`,
  `Number of steps`, `Time constant` or `None`. The sweep value replaces the value of the matching field pair; the
  type dropdown of that pair still decides its meaning (sweeping `Frequency in Hz` while **PeriodFrequency** is
  `Period in s` sweeps the period).
- **Channel**: `1` to `4`, the slot of the power module.
- **Waveform**: `Sine`, `Step`, `Ramp`, `Staircase`, `Pulse`, `Trapezoid` or `Exponential`.
- **PeriodFrequency**: `Period in s` or `Frequency in Hz`, with its value. Not used by **Step**.
- **AmplitudeHiLevel**: `Amplitude in V` or `High level in V`, with its value.
- **OffsetLoLevel**: `Offset in V` or `Low level in V`, with its value. Except for **Sine**, the value is always the
  low level.
- **DelayPhase**: `Phase in deg` or `Delay in s`, with its value. Not used by **Sine**.
- **DutyCyclePulseWidth**: `Duty cycle in %`, `Pulse width in s`, `Number of steps` or `Time constant`, with its
  value. **Pulse** and **Trapezoid** need `Duty cycle in %` or `Pulse width in s`. **Staircase** takes the value as
  number of steps and **Exponential** as time constant in s, whatever type is selected.
- **RiseTime**: rise time in s of ramp and trapezoid, time in s of staircase and exponential.
- **FallTime**: fall time in s of the trapezoid.

A value field left empty takes the value 1 (period or frequency, amplitude or high level, rise and fall time) or 0
(all others). Text that is no number stops the run with a message naming the field.

---

### Measurement Output:

- **Voltage in V**: measured output voltage of the channel, in V.
- **Current in A**: measured output current of the channel, in A.

---

### Known limitations:

- Only voltage arbitrary waveforms; current waveforms (`ARB:FUNC:TYPE CURR`), user-defined lists and a finite number
  of repetitions are not supported.
- The sweep modes `Number of steps` and `Time constant` change nothing: the waveform is aborted, sent again unchanged
  and restarted.
- At every sweep point the whole waveform is aborted, sent again and restarted, also when the swept value does not
  belong to the selected waveform (e.g. `RiseTime` with **Sine**).
- **Sine** ignores **DelayPhase**: no phase or delay is sent.
- **Step** takes the **DelayPhase** value as delay in s, also when `Phase in deg` is selected.
- The driver does not check that the times fit into the period: a negative end time is sent as it is. The error queue
  of the instrument is not read, so a refused setting does not stop the run.
- **Number of steps** is sent as a decimal number (e.g. `5.0`).
