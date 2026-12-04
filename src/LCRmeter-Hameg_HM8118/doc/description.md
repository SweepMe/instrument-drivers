# Hameg HM8118

LCRmeter driver for the Hameg HM8118 LCR bridge. It measures resistance R and reactance X of the impedance in the
parallel equivalent circuit, and can sweep the frequency or the voltage bias.

## Requirements

- Connection via COM (9600 baud) or GPIB.

## Parameters

- **SweepMode**, **StepMode**: `Frequency in Hz` or `Voltage bias in V`, or `None`. Frequencies are rounded to the
  nearest of the 69 frequencies of the HM8118 between 20 Hz and 200 kHz.
- **Frequency**: 20 Hz to 200 kHz.
- **ValueRMS**: RMS voltage of the AC signal, 0.05 V to 1.5 V.
- **ValueBias**: voltage bias, 0 V to 5 V.
- **Integration**: `Fast`, `Medium` or `Slow`.
- **Average**: number of averages; 1 switches averaging off.
- **Trigger**: `Internal` triggers each measurement by software; `External` waits for a TTL pulse after
  **TriggerDelay** (0 to 40 s).
- **ExternalBias**: not used yet.

## Measurement output

| Variable | Unit |
|---|---|
| R | V/A |
| X | V/A |
| Frequency | Hz |
| Voltage bias | V |

## Procedure

- Initialize: checks the values, resets the LCR bridge, locks its front panel and sets parallel circuit and auto
  range.
- The bias is switched on at the start of the run and off at its end.
- At the end of the run the LCR bridge is set to 1 kHz, 0.1 V, C-D display, continuous measurement and 0 V bias,
  and the front panel is unlocked.
