# Ametek Signal Recovery 7265 DSP

LockIn driver for the Ametek Signal Recovery 7265 DSP lock-in amplifier. It returns magnitude, phase, frequency,
sensitivity, noise density, AC gain and time constant, and can sweep the frequency of the internal oscillator.

## Requirements

- Connection via GPIB. COM is offered, but the driver waits for each command by reading the GPIB status byte, which a
  COM port does not provide.

## Parameters

- **SweepMode**: `Oscillator frequency in Hz` sets the oscillator frequency per point. It needs **Source** `Internal`.
- **Source**: reference `Internal`, `External TTL Rear` or `External Analog Front`. With `Internal`,
  **OscillatorFrequency** (Hz) and **OscillatorAmplitude** (V) are set at the start of the run.
- **Input**: voltage input A, -B or A-B, or current input B (high bandwidth or low noise), each at the front or rear
  reference input.
- **Sensitivity**: `Auto sensitivity` or a fixed sensitivity. With a current input, the labels in A are used; the
  low noise mode supports 2 fA to 10 nA. With `Auto sensitivity`, the auto sensitivity runs at every point.
- **Gain**: `Auto gain` or a fixed AC gain. The available AC gains might depend on the sensitivity, and a fixed AC
  gain does not work correctly with `Auto sensitivity`.
- **TimeConstant**: 10 µs to 100 ks. Another value can be typed in, then the next longer time constant is used.
  `Auto time - 10 periods` sets the time constant at every point to at least 10 periods of the measured frequency; the
  number of periods can be changed.
- **WaitTimeConstants**: number of time constants waited at every point before the values are read.
- **Filter1**: line frequency notch filter. **Filter2**: synchronous filter.
- **Slope**, **Coupling**, **Ground**: output filter slope, input coupling and shield ground.

## Measurement output

| Variable | Unit |
|---|---|
| Magnitude | V or A, depending on **Input** |
| Phase | deg |
| Frequency | Hz |
| Sensitivity | V or A |
| Noise density | V/sqrt(Hz) or A/sqrt(Hz) |
| AC Gain | dB |
| Time constant | s |

The noise density can only be measured up to 60 kHz; above, it is returned as NaN.

## Procedure

- Initialize: front panel control is disabled, the display light is switched on and the default settings are
  restored. At the end of the run, the front panel control is enabled again.
- At the start of the run, all settings are sent and the phase is adjusted once (`AQN`).
