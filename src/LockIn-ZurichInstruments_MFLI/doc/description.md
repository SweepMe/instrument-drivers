# Zurich Instruments MFLI

Driver for the Zurich Instruments MFLI lock-in amplifier, using demodulator 0. The MF instruments are
multi-function instruments; to use the same instrument in another configuration (e.g. as impedance
analyzer with the MFIA driver), end the session and use the other driver.

The instrument is not addressed via a serial or GPIB port. The driver uses the LabOne API and lists
the device IDs (e.g. `dev1234`) that the LabOne Data Server can reach.

## Requirements

* SweepMe! 1.6.1 or newer (Python 3.14). The LabOne Python API `zhinst-core` comes with the driver.
* LabOne with a running Data Server. A USB connection needs the LabOne USB driver.

## Parameters

* **Input**: current input "I", voltage input "V" or differential voltage input "diff V".
* **Slope**: filter slope of the demodulator, 6 dB to 48 dB (filter order 1 to 8).
* **TimeConstant**: a time constant in s, e.g. `0.200`, or a list that chooses the time constant from
  the last measured R: `0.1 < 1e-8 > 0.15 < 1e-9 > 0.25` means 0.1 s above R = 1e-8, 0.15 s between
  1e-8 and 1e-9, and 0.25 s below 1e-9. The R values must be descending. The time constant changes
  after the point at which R crossed a threshold, so it is not suited for big jumps.
* **WaitTimeConstants**: waiting time before each measurement, as a number of time constants, or
  `auto : x` with a settle value 0 <= x < 1: the driver waits until the filter response has reached
  the fraction x of its final value. For a filter order 8 and 0.99 this corresponds to 16 time
  constants.
* **Coupling**: AC or DC coupling of the voltage input.
* **Ground**: floating or grounded input.
* **Source**: reference source, the internal oscillator or an external reference at Aux In 1 or 2.
* **OscillatorFrequency**: frequency of the internal oscillator in Hz, needed with the source
  "Internal".
* **Sensitivity**: "Auto" uses the autorange of the instrument. "Auto optimise" additionally tries a
  ten times lower current range before each measurement when the signal is below 22 % of the range,
  as the autorange may keep the range too high. The signal also changes with the range, so use this
  option carefully. It only applies to the current input.
* **Gain**: determined by the measurement range of the instrument.

At the end of the run the time constant is set back to 0.1 s. A Signal Output is not supported.

## Returned values

| Variable | Unit | Description |
| --- | --- | --- |
| R | A or V | magnitude of the demodulated signal |
| Theta | deg. | phase of the demodulated signal, as returned by the LabOne API |
| TC | s | time constant used for the measurement |
