# Ametek Signal Recovery 7280 DSP

LockIn driver for the Ametek Signal Recovery 7280 DSP lock-in amplifier. It returns magnitude, phase, frequency,
sensitivity, AC gain and noise density, and can sweep the frequency of the internal oscillator.

## Requirements

- Connection via COM (9600 baud) or GPIB.

## Parameters

- **SweepMode**: `Oscillator frequency in Hz` sets the oscillator frequency per point; the oscillator amplitude is set
  at the start of the run.
- **Source**: reference `Internal`, `External TTL Rear` or `External Analog Front`.
- **Input**: voltage input A, -B or A-B, or current input B (normal, low noise or high bandwidth), each at the front
  or rear reference input.
- **Sensitivity**: `Auto sensitivity` or a fixed sensitivity from 10 nV to 1 V. With `Auto sensitivity`, the auto
  sensitivity is started at every point.
- **Gain**: `Auto gain` or a fixed AC gain. A fixed AC gain can only be set if the sensitivity allows it, so it does
  not work correctly with `Auto sensitivity`.
- **TimeConstant**: 1 µs to 100 ks. Time constants up to 200 µs use the fast mode.
- **WaitTimeConstants**: number of time constants waited at every point before the values are read.
- **Filter1**: line frequency notch filter. **Filter2**: synchronous filter.
- **Slope**, **Coupling**, **Ground**: output filter slope, input coupling and shield ground.

## Measurement output

| Variable | Unit |
|---|---|
| Magnitude | V or A, depending on **Input** |
| Phase | deg |
| Frequency | Hz |
| Sensitivity | V |
| AC Gain | dB |
| Noise density | V/sqrt(Hz) or A/sqrt(Hz) |

The noise density can only be measured up to 60 kHz.

## Procedure

- Initialize: front panel control is disabled, the display light is switched on and the default settings are
  restored. At the end of the run, the front panel control is enabled again.
- At the start of the run, all settings are sent and the phase is adjusted once (`AQN`).
