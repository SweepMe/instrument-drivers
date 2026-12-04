# HP 4284A LCR Meter

Measures impedance with an HP 4284A precision LCR meter at a frequency, oscillator level and DC bias that can be
swept, either point by point or as a list sweep that the instrument runs on one trigger.

## Requirements

- Connection via GPIB. A VISA runtime with GPIB support must be installed.

## Parameters

- **SweepMode**, **StepMode**: the quantity set by the sweep or step values: frequency in Hz, bias voltage in V, bias
  current in A, or oscillator RMS voltage in V.
- **ValueTypeRMS**, **ValueRMS**: oscillator level as RMS voltage or current.
- **ValueTypeBias**, **ValueBias**: DC bias as voltage or current. A sweep or step of a bias quantity sets the bias
  type instead.
- **Frequency**: oscillator frequency in Hz.
- **OperatingMode**: measured parameters, `R-X`, `Cp-D`, `Cp-Gp` or `Cs-Rs`.
- **ALC**: automatic level control of the oscillator.
- **Integration**, **Average**: integration time (`Short`, `Medium`, `Long`) and number of averaged measurements.
- **Trigger**: `Software` triggers each point from SweepMe!; `Internal` and `External` use the trigger of the
  instrument.
- List sweep (sweep value `List sweep` of the LCRmeter module): **ListSweepType** `Sweep` (start, end, step width or
  number of points, linear or logarithmic), **ListSweepDual** to append the values in reverse order, and
  **ListSweepDelaytime**, the hold time before each list point (0 keeps the setting of the instrument, otherwise at
  least 100 µs and at most 60 s). At most 10 list points are possible, including the reversed values of
  **ListSweepDual**.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| R, Cp or Cs | Ohm or F | first parameter of the operating mode |
| X, D, Gp or Rs | Ohm, -, S or Ohm | second parameter of the operating mode |
| Frequency | Hz | frequency of the measurement |
| Voltage bias or Current bias | V or A | DC bias |
| Time stamp | s | only with a list sweep: time stamp of each list point |

With a list sweep, the variables hold the values of all list points.

## Notes

- The instrument is not reset at the start, as a reset sets the oscillator to 1 V, which can harm sensitive devices.
  Instead, the operating mode, ranges, display line, integration time, frequency, ALC and cable correction are read
  at the start of the run and restored at its end.
- The cable correction is set to 0 m and the impedance range to auto.
- At the end of the run the bias is set to 0 V, the oscillator to 20 mV and the trigger to internal.
