# Signal (Agilent 33600A)

**Module**: Signal

## Description

Controls one channel of an Agilent/Keysight 33500 or 33600 series waveform generator over USB or GPIB: waveform,
frequency or period, amplitude and offset or high and low level, duty cycle or pulse width, delay or phase, and the
output load. One of these quantities can be swept.

## Usage

- Choose the channel (1 or 2) and the waveform. For an arbitrary waveform, enter `Arbitrary: <file name>` (or only
  the file name): the extension is removed and the name is sent in upper case. The run stops if the generator does
  not know the waveform.
- The sweep value is set at every point; frequency, amplitude and offset are sent again each time.

## Parameters

- **SweepMode** — the swept quantity, or `None`.
- **PeriodFrequency** / **PeriodFrequencyValue** — frequency in Hz or period in s.
- **AmplitudeHiLevel** / **AmplitudeHiLevelValue**, **OffsetLoLevel** / **OffsetLoLevelValue** — the levels in V;
  any combination of amplitude or high level with offset or low level.
- **DutyCyclePulseWidth** / **DutyCyclePulseWidthValue** — duty cycle in % (pulse and square) or pulse width in s
  (pulse).
- **DelayPhase** / **DelayPhaseValue** — phase in degrees or delay in s (converted to a phase at the frequency).
- **Impedance** — the expected load: `High-Z` or `50 Ohm`.

## Returns

- The swept quantity. Frequency, period, amplitude, offset and the levels are read back from the generator; duty
  cycle, pulse width, delay and phase return the set value. Only frequency (Hz) and period (s) have their own unit;
  the other quantities are labeled V.

## Commands

In Instrument Control the driver offers `get_identification`, `set_output_load`, `set_voltage_autorange`,
`set_function`, `set_user_function`, `get_user_function`, `apply_waveform`, `get_applied_waveform`, `set_frequency`,
`set_amplitude`, `set_offset`, `set_pulse_width`, `set_pulse_duty_cycle`, `set_square_duty_cycle`, `set_phase`,
`set_output` and `get_output`.
