# Signal (Agilent 33220A)

**Module**: Signal

## Description

Controls an Agilent 33220A function/arbitrary waveform generator over USB or GPIB: waveform, period or frequency,
amplitude or high level, offset or low level. One of these quantities can be swept; its value is read back from the
generator at every point.

## Usage

- At the start of the run the generator is reset and its automatic voltage range is switched on; at the end it is
  reset again and returned to local control.
- The waveform `Arb` uses the arbitrary waveform that is selected on the generator.
- The sweep modes `Phase [deg]` and `Delay [s]` are not supported (the phase commands need Option 001); choosing
  them stops the run with a message.

## Parameters

- **SweepMode** — the swept quantity, or `None`.
- **Waveform** — Sine, Square, Ramp, Pulse, Noise, DC or Arb.
- **PeriodFrequency** / **PeriodFrequencyValue** — period in s or frequency in Hz.
- **AmplitudeHiLevel** / **AmplitudeHiLevelValue** — amplitude or high level in V.
- **OffsetLoLevel** / **OffsetLoLevelValue** — offset or low level in V.

## Returns

- The swept quantity as read back from the generator, e.g. **Frequency** in Hz.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `go_to_local`, `set_voltage_autorange`,
`set_function`, `set_output`, and a setter and a reader for frequency, period, amplitude, offset, high level and
low level (`set_frequency`, `get_frequency`, ...).
