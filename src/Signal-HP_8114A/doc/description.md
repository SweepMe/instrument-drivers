# HP 8114A Pulse Generator

Sets the pulse parameters of an HP 8114A pulse generator and sweeps one of them.

## Requirements

- Connection via GPIB. A VISA runtime with GPIB support must be installed.

## Parameters

- **SweepMode**: the swept quantity: frequency, period, high level, low level, phase, delay, pulse width or duty
  cycle, or `None`.
- **Waveform**: `Pulse positive` or `Pulse negative` (polarity).
- **PeriodFrequency**, **PeriodFrequencyValue**: frequency in Hz or period in s.
- **AmplitudeHiLevelValue**, **OffsetLoLevelValue**: high and low level in V.
- **DelayPhase**, **DelayPhaseValue**: phase in degrees or delay in s.
- **DutyCyclePulseWidth**, **DutyCyclePulseWidthValue**: duty cycle in % or pulse width in s.
- **Impedance**: the load the levels refer to, `50 Ohm` or `High-Z`.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| the first word of the **SweepMode** label, e.g. Frequency, Pulse, Duty | as in **SweepMode** | the value read back from the instrument |

No variable is returned with **SweepMode** `None`.

## Notes

- At the start of a run the instrument is reset (`*RST`) and its voltage protection limits are switched off.
- At the end of the run the driver presses the LOCAL key; it can happen that the instrument does not return to local
  operation, and that the output does not switch off after the measurement.
