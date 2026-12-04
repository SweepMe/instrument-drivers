# Signal (Siglent SDG series)

**Module**: Signal

## Description

Controls one channel of a Siglent SDG series function/arbitrary waveform generator over USB or LAN (TCPIP): waveform,
frequency or period, amplitude or high level, offset or low level, phase or delay, duty cycle or pulse width, the mean
and standard deviation of noise, and the output load. One of these quantities can be swept. Thanks to TU Dresden/Jacob
Hille for the initial version of this driver.

## Usage

- Choose the channel (`CH1` or `CH2`). Each channel needs its own driver instance in the sequencer.
- When the driver is configured, the output load and the whole signal are set; at every sweep point the signal is set
  again with the new sweep value. The output is switched on when the driver enters a sequencer branch and off when it
  leaves it.
- Phase or delay is not sent for the Pulse, Noise and DC waveforms; frequency is not sent for Noise and DC. A delay is
  converted into a phase with the frequency (phase = delay x frequency x 360°).
- Duty cycle is used by the Square and Pulse waveforms, pulse width only by the Pulse waveform.

## Requirements

- Connection over USB (USBTMC) or LAN (TCPIP, VISA).

## Parameters

- **Channel** — `CH1` or `CH2`.
- **SweepMode** — the swept quantity, or `None`.
- **Waveform** — Sine, Square, Ramp, Pulse, Noise or DC.
- **PeriodFrequency** / **PeriodFrequencyValue** — frequency in Hz or period in s.
- **AmplitudeHiLevel** / **AmplitudeHiLevelValue** — peak-to-peak amplitude, high level, or the mean level of noise,
  in V.
- **OffsetLoLevel** / **OffsetLoLevelValue** — offset, low level, or the standard deviation of noise, in V.
- **DelayPhase** / **DelayPhaseValue** — phase in deg or delay in s.
- **DutyCyclePulseWidth** / **DutyCyclePulseWidthValue** — duty cycle in % (0 to 100) or pulse width in s.
- **Impedance** — output load, `High-Z` or `50 Ohm`.

## Outputs

- The sweep value of the chosen sweep mode, e.g. **Frequency** in Hz. Amplitude, levels and offset are returned in V;
  pulse width, delay and phase are returned with the unit V too (kept for compatibility with existing results).

## Limitations

- The Noise waveform needs `Mean level in V` and `Standard deviation in V`, and these two can only be used with Noise.
  Noise cannot be combined with an amplitude, level or offset sweep.
- Arbitrary waveforms (`Arbitrary: <file name>`) are not supported yet; choosing one stops the run with a message.
- Trigger, burst and modulation are not supported.
- Delay and pulse width are entered in s only.

## Commands

In Instrument Control the driver offers `get_identification`, `set_output`, `set_impedance`, `set_waveform`,
`set_frequency`, `set_amplitude`, `set_offset`, `set_phase`, `set_duty_cycle`, `set_pulse_width` and `set_noise`.
All commands except `get_identification` take the channel (1 or 2) as their first parameter.
