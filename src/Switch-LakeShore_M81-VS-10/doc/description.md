# VS-10 module of LakeShore M81

- Provide a precision voltage source (up to 10 V, 100 mA) using the VS-10 module of the LakeShore M81 Synchronous Source Measure System.
- Three physical source channels (S1, S2 and S3) are available in the M81. Install the VS-10 in one of them and select the corresponding channel number in SweepMe!.

## Features implemented in this driver

- **Shape**: DC, Sine, Triangle, Square
- **Frequency**: Settable for all non-DC shapes, from 0.1 mHz up to 100 kHz for sine and up to 5 kHz for triangle and square shapes. A synchronized source takes the frequency of its sync source, so the field is hidden while Sync is on and a frequency sweep is refused.
- **Duty**: For Square and Triangle shapes the duty cycle can be set (0.0–1.0; device supports 0.001–0.999 increments) via `SOURce#:DCYCle`. Duty values 0 and 1 produce DC-like waveforms.
- **Ranging**:
  - Auto ranging: For all shapes
  - Manual DC range: For all shapes
  - Manual AC range: For all non-DC shapes  
  Available ranges: 10 V, 1 V, 100 mV, 10 mV
- **Advanced settings**:
  - **Sync**: enable/disable sync + source and phase (-360° to +360°) for non-DC shapes. The sync source must be another channel than the VS-10 itself.
  - **Current protection level**: DC protection. This is a DC-limited protection (does not limit >100 Hz AC components). Default is 100 mA.
  - **High / Low voltage output software limits**: Bounds are -10 V .. +10 V, and the high limit must be above the low limit. When shape ≠ DC, the limit is applied to (offset + amplitude). The driver refuses an amplitude that, together with the offset, exceeds the limits.
  - An empty field of these three settings keeps the module's preset value (100 mA, +10 V, -10 V); any number, also 0, is sent.

## Behavior notes

- The VS-10 supports separate AC and DC ranges. When Auto is selected the module will pick the lowest range that supports the configured amplitude and offset. Use Manual range only if you know the desired performance window.
- The hardware current protection is a **DC** limit and will not limit high-frequency (>100 Hz) currents. If AC components exceed the DC limit, the protection may not respond as expected.
- Duty values of 0 or 1 produce constant waveforms (sawtooth/saturated). Use values inside 0.001–0.999 for periodic shapes.

## Commands

In Instrument Control the driver offers the commands it uses in a run, acting on the source channel selected in the
field "Channel": `get_identification`, `get_module_model`, `preset`, `set_voltage_autorange`, `set_dc_voltage_range`,
`set_ac_voltage_range`, `set_shape`, `set_duty`, `set_sync`, `set_sync_source`, `set_sync_phase`,
`set_low_voltage_limit`, `set_high_voltage_limit`, `set_current_protection` (in A), `set_dark_mode`, `set_amplitude`,
`set_offset`, `set_frequency`, `set_output`, and the read-backs `get_amplitude`, `get_rms_amplitude`, `get_offset` and
`get_frequency` (the frequency of the sync source while synchronized). They take the instrument's own spellings (e.g.
`SINusoid`, `SQUAre`).
