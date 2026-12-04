# LockIn driver for the CM-10 module of the LakeShore M81-SSM

- Measures AC currents phase-sensitively using the CM-10 current measure module of the LakeShore M81 Synchronous
  Source Measure System.
- Three physical measure channels (M1, M2 and M3) are available on the M81. Connect your CM-10 module to one of them
  and select the corresponding channel in SweepMe!.

## CM-10 Lock-In Mode

In lock-in mode, the CM-10 performs **phase-sensitive AC current detection** at a defined reference frequency.  
Instead of returning a single amplitude value, the module outputs **two components** of the response vector
and **four additional parameters**:

- **X** - the in-phase current (aligned with the reference)
- **Y** - the quadrature current (90 degree out of phase)
- **Magnitude** - the magnitude R of the signal
- **Phase** - the phase angle in degrees
- **Frequency** - the lock-in frequency
- **Lock-In DC** - the detected DC component of the signal (only available when 'High pass digital filter' is ON.)

Special values: **NaN** indicates that the PLL is unlocked or the value is invalid. An overload is returned as the
instrument's value 9.9e37, so that it still shows up in the plot; choose a larger sensitivity (or Auto) then.

Each measurement point waits until the instrument reports the values as settled. "WaitTimeConstants" adds a wait time
of the given number of time constants per point; "Auto" relies on the settling flag alone.

### Reference frequency for Lock-In Mode
- The CM-10 lock-in mode only works when a **source module of the M81 is generating an AC output**
or an external reference signal is provided at "Reference In".
- The lock-in frequency = the reference's AC output frequency.
- You do not set the lock-in frequency on the CM-10.
- If no AC source is active, Lock-In measurements at the CM-10 will return zero or noise.

## Sweep modes

- **Sensitivity in A**: the sweep value is a range label of the Sensitivity field (e.g. "10 µA") or a range in A.
- **Time constant in s**: the sweep value is a time constant in s (0.0001 to 10000), or a text containing "off" to
  switch off the traditional low pass output filter.

## Restrictions

- The 100 mA range cannot be used with filter optimization "Highest reserve".
- A bias voltage other than 0 cannot be used with filter optimization "Lowest noise".
- The driver resets the module to its power-on defaults (PRESet) at the start of a run and then sets every setting
  offered in the GUI.

## Commands

In Instrument Control the driver offers the commands it uses in a run, acting on the measure channel selected in the
field "Channel": `get_identification`, `get_module_model`, `preset`, `set_mode`, `set_range` (0 A for autorange),
`set_output_filter`, `set_time_constant`, `set_output_filter_rolloff`, `set_reference_source`, `set_harmonic`,
`set_psd_averaging`, `set_reference_cycles`, `auto_phase`, `set_phase_shift`, `set_analog_filter`,
`set_filter_optimization`, `set_lowpass_filter`, `set_highpass_filter`, `set_dark_mode`,
`set_digital_highpass_filter`, `set_frequency_range_threshold`, `set_bias`, `set_bias_voltage`, and the readers
`fetch_lockin_values` and `fetch_dc_current`. They take the instrument's own spellings (e.g. `RIN`, `F1000`, `NOISe`).
