# Switch (Stanford SR570)

**Module**: Switch

## Description

Sets up a Stanford Research Systems SR570 low-noise current preamplifier over RS-232: sensitivity, input offset
current, bias voltage, filters, gain mode, signal inversion and blanking. The sensitivity or the bias voltage can be
swept. Thanks to Jakob Wolansky (TU Dresden) for contributing to the improvement of the driver.

## Requirements

- An RS-232 connection (9600 baud, 8 data bits, no parity, 2 stop bits). The SR570 is listen-only: it never answers.
  Its data pins 2 and 3 are shorted, so every command comes back as an echo, which the driver reads.

## Usage

- SweepMode `None`: all settings are sent once at the start of the run.
- SweepMode `Sensitivity in A/V`: each sweep value is rounded to the nearest sensitivity step (1, 2 or 5 times a power
  of ten) between 1 pA/V and 1 mA/V. A value outside this range stops the run.
- SweepMode `Voltage in V`: the bias voltage is switched on and set to each sweep value (-5 V to +5 V).
- The ERROR LED on the front panel lights when the SR570 receives an unknown or improperly worded command.

## Parameters

- **Use bias voltage**, **Bias voltage -5..+5 [V]** — the bias voltage; an empty field means 0 V.
- **Use input offset current**, **Input offset current sign**, **Input offset current** — the calibrated input offset
  current from 1 pA to 5 mA.
- **Input offset uncalibrated**, **Uncalibrated input offset vernier -100..+100 [%]** — the uncalibrated vernier,
  with a resolution of 0.1 %.
- **Filter**, **High pass filter**, **Low pass filter** — filter type and 3 dB frequencies. The high pass filter goes
  up to 10 kHz; for the band pass, the low pass frequency must be above the high pass frequency.
- **Sensitivity**, **Sensitivity uncalibrated**, **Uncalibrated sensitivity vernier 0..100 [%]** — the gain.
- **Gain mode** — low noise, high bandwidth or low drift.
- **Invert signal**, **Blank front-end output**.

Values outside the ranges stop the run with a message; earlier versions clipped them to the limit.

At the start of the run the instrument is reset; at the end an overload condition is cleared and the bias voltage is
switched off.

## Returns

- **Sensitivity** in A/V — the sensitivity that was set.
- **Bias** in V — the bias voltage that was set, 0 when the bias voltage is not used.

## Commands

In Instrument Control the driver offers `reset`, `reset_overload`, `set_sensitivity`, `set_sensitivity_uncalibrated`,
`set_uncalibrated_sensitivity_vernier`, `set_input_offset_current_enabled`, `set_input_offset_current`,
`set_uncalibrated_input_offset_vernier`, `set_input_offset_current_positive`, `set_input_offset_uncalibrated`,
`set_gain_mode`, `set_signal_inverted`, `set_bias_voltage_enabled`, `set_bias_voltage`, `set_filter_type`,
`set_lowpass_frequency`, `set_highpass_frequency` and `set_frontend_blanked`. The SR570 has no identification query.
