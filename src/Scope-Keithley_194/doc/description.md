# Scope (Keithley 194)

**Module**: Scope

## Description

Records a waveform of one channel of a Keithley 194 or 194A high speed voltmeter (4.5/3.5 digits, up to 1 MS/s) over
GPIB. The driver uses the waveform mode of the instrument and transfers the samples in binary format. For single
values, use the Logger driver of the Keithley 194.

## Usage

- Select exactly one of the channels CH1 and CH2. The other channel is set to a single external trigger, so that it
  does not acquire.
- Enter the sampling rate in samples per s and the time range in s. The number of samples follows from both.
- Choose the trigger source. The internal triggers start the acquisition immediately in the measure phase, the
  external triggers wait for the external trigger input, and the slope triggers wait for the signal to cross the
  trigger level.

## Requirements

- A GPIB interface that is listed by VISA.

## Parameters

- **Sampling rate** — in samples per s, rounded to whole Hz.
- **Time range** — the measurement duration in s.
- **Trigger source** — `Continuous (int)`, `Single (int)` (immediate), `Continuous (ext)`, `Single (ext)` (external
  trigger input), `Continuous (pos. slope)`, `Single (pos. slope)`, `Continuous (neg. slope)`, `Single (neg. slope)`
  (on a slope of the signal).
- **Trigger level** — in V, used by the slope triggers only.
- **Trigger delay** — in s.
- **Filter** — `Off`, `500kHz`, `50kHz`.
- **Range** of the selected channel — `320 mV`, `3.2 V`, `32 V`, `200 V`. Autoranging is not available in waveform
  mode.
- **Coupling** of the selected channel — `DC`, `AC`, `Ground`.

## Outputs

- **Time** in s — from 0 to the time range, one value per sample.
- **<Channel name>** in V — the samples of the selected channel, named by its channel name.

## Limitations

- Only one channel can be recorded at a time.
- The instrument chooses 8-bit samples above 100 kHz or above 32768 samples, else 16-bit samples; the driver takes
  the bit depth from the header of the binary data.
- The samples are scaled with the range selected in SweepMe!, not with the range information the instrument sends in
  the header.
- At the end of the run the trigger is set back to continuous.

## Commands

In Instrument Control the driver offers `enable_eoi_disable_holdoff`, `set_binary_data_format`,
`clear_waveform_output`, `select_waveform_mode`, `disable_channel`, `select_channel`, `set_sampling_rate`,
`request_sampling_rate_status`, `set_acquisition_time`, `request_number_of_samples_status`, `set_range`, `set_filter`,
`set_coupling`, `set_trigger_delay`, `disable_reading_buffer`, `set_continuous_talk_trigger`, `arm_trigger` and
`fetch_voltages`. The commands without a channel act on the channel selected last with `select_channel`.
`fetch_voltages` scales the samples with the range set last by `set_range`. The 194 has no identification query (only
status words such as `U0`), so the driver offers no `get_identification`.
