# Logger driver for the CM-10 module of the LakeShore M81-SSM

- Logs the current measured by the CM-10 current measure module of the LakeShore M81 Synchronous Source Measure
  System.
- Three physical measure channels (M1, M2 and M3) are available on the M81. Connect your CM-10 module to one of them
  and select the corresponding channel in SweepMe!.
- Lock-in measurements are available through the LockIn driver of the M81 CM-10.

## Modes and returned variables

- **DC mode**: returns **Current DC** in A.
- **AC mode**: returns **Current RMS** in A.

Special values: **+inf** indicates a range overload, **NaN** indicates that the value is invalid or still settling.

## Parameters

- **Range limit**: 100 mA down to 1 nA in decades, or Auto. The 100 mA range is not available with the filter
  optimization "Highest reserve"; the driver raises an error for this combination.
- **Averaging time (NPLC)**: 0.01 to 600 power line cycles. Each reading waits for settling plus the averaging time.
- **Enable bias voltage** and **Bias voltage in V**: a bias voltage other than 0 V cannot be used with the filter
  optimization "Lowest noise". The bias is set after the filter settings, as the instrument otherwise shows a warning
  on its touch panel.
- **Analog input filter**: hardware low pass (and, in AC mode, high pass) filter with corner frequencies 10 Hz to
  10 kHz and 6 or 12 dB/oct, optimized for "Lowest noise" or "Highest reserve".
- **Turn off LED**: switches the LEDs of the module off.

At the start of a run the module is reset to its power-on defaults (`SENSe#:PRESet`).

## Commands

In Instrument Control the driver offers the commands it uses in a run, acting on the measure channel selected in the
field "Channel": `get_identification`, `get_module_model`, `preset`, `set_mode`, `set_range` (0 A for autorange),
`set_nplc`, `set_bias`, `set_analog_filter`, `set_filter_optimization`, `set_lowpass_filter`, `set_highpass_filter`,
`set_dark_mode`, and the readers `get_dc_current` and `get_rms_current`. They take the instrument's own spellings
(e.g. `F1000`, `NOISe`).
