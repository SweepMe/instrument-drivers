# Scope (Keysight Infiniium EXR/MXR/UXR)

**Module**: Scope

## Description

Records the waveforms of up to four analog channels of a Keysight Infiniium EXR, MXR or UXR oscilloscope over USB
(SCPI). Main functions only; tested with an EXR.

## Usage

- Select the channels to read and give each a name; at least one channel must be selected.
- The driver does not reset the instrument, so settings made on the front panel stay unless the driver sets them.
  At the start of the run it clears the status registers and selects the ASCII waveform transfer of the true
  sampling points (no interpolation).
- Each measurement point starts an acquisition (`Single`, or `Continuous` which is stopped once the acquisition is
  done), waits for it and reads the waveforms of the selected channels.

## Requirements

- USB connection (USBTMC); the Port field lists instruments whose identification starts with `Keysight,EXR`.

## Parameters

- **Trigger source** — `As is`, `CHAN1` to `CHAN4`, `AUX` or `LINE`. With a source other than `As is`, the trigger
  level is set for that source.
- **Trigger slope** — `As is`, `Rising` or `Falling`.
- **Trigger level in V** — set for the selected trigger source. A level given as the number 0 (from a pysweepme
  script) sets the trigger level to 50 % of the signal instead; the level the Scope module passes as text is always
  set as it is.
- **Trigger delay in s** — the trigger delay time; the driver also waits this long after starting the acquisition.
- **Trigger timeout in s** — in steps of 0.2 s. When the acquisition is not done within the timeout, the acquisition
  is stopped and the run stops with an error.
- **Acquisition** — `Single` or `Continuous`. In continuous mode the display is cleared before each acquisition,
  which resets the averaging counter.
- **Average** — `None`, or the number of acquisitions to average; with averaging an acquisition is done only when
  all averages are taken.
- **Sampling rate** in samples per s — set with the 10 bit ADC resolution only; other resolutions use the sampling
  rate AUTO. The memory depth is always AUTO.
- **ADC resolution** — 10 to 16 bits; a higher resolution reduces the sampling rate and the bandwidth.
- **Time range in s** or **Time scale in s/div** — the timebase, referenced to the center of the screen.
- **Time offset in s** — `As is` or an empty field leaves the offset unchanged.
- **Voltage range in V** or **Voltage scale in V/div** — per channel; an empty offset field leaves the channel offset
  unchanged.

The driver always uses real time acquisition and the triggered sweep mode, and switches off the display of the
channels that are not selected.

## Outputs

- **Time** in s — the time axis of the waveforms.
- **CH\<n\> \<name\>** in V — one waveform per selected channel.

## Limitations

- Channels 1 to 4 only; the waveform transfer in ASCII is slow for long records.
- The trigger level of 50 % is selected only by a numeric 0 from a script, not from the Scope module (kept as in the
  earlier versions of this driver).

## Commands

In Instrument Control the driver offers `get_identification`, `clear_status`, `set_waveform_format`,
`set_waveform_type`, `set_acquisition_mode`, `set_averaging`, `set_average_count`, `set_memory_depth_auto`,
`set_sample_rate`, `set_sample_rate_auto`, `set_adc_resolution`, `set_time_reference`, `set_trigger_source`,
`set_trigger_level`, `set_trigger_level_fifty_percent`, `set_trigger_slope`, `set_trigger_delay`, `set_trigger_sweep`,
`set_time_range`, `set_time_scale`, `set_time_offset`, `set_channel_display`, `set_channel_range`, `set_channel_scale`,
`set_channel_offset`, `clear_display`, `run_single`, `run_continuous`, `stop_acquisition`, `is_acquisition_done`,
`get_operation_complete`, `get_waveform_preamble`, `set_waveform_channel` and `fetch_waveform`. `fetch_waveform`
reads the waveform in the ASC format only.
