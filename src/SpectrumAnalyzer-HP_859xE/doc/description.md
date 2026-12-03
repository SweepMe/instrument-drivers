# HP 859xE Spectrum Analyzer

Records the spectrum of trace A of an HP 859xE spectrum analyzer: one sweep, or the maximum or minimum of several
sweeps. It might work for 856xA, 856xE and 859xA instruments as well, but this is untested.

## Requirements

- Connection via GPIB. A VISA runtime with GPIB support must be installed.

## Parameters

- **Frequency label 1**, **Frequency value 1**, **Frequency label 2**, **Frequency value 2**: the frequency range as
  center frequency and span, or as min and max frequency, in Hz. Center goes with span and min with max. The
  frequencies are rounded to whole Hz, both when sent and for the returned frequency axis.
- **Reference level in dBm**: currently not sent to the instrument.
- **Resolution bandwidth**: `Auto` or 30 Hz to 5 MHz. Bandwidths below 1 kHz need option 130; 200 Hz, 9 kHz and
  120 kHz are for EMI measurements only.
- **Video bandwidth**: `Auto` or 1 Hz to 3 MHz. 1 Hz needs option 130.
- **Video averaging**: helps to find small peaks near the noise level.
- **Trace mode**: `Current` records one sweep; `Max hold` and `Min hold` record **Trace mode integration** sweeps
  and keep the maximum or minimum of each point.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Frequency | Hz | the 401 frequencies of the trace |
| Power | dBm | the 401 powers of trace A |

## Notes

- The frequencies are calculated from the set range, not read from the instrument.
- At the end of the run video averaging is switched off, the traces are cleared and the analyzer returns to
  continuous sweeps.
- The port timeout is 100 s for very slow sweeps.
