# Scope (Rigol DHO1000 series)

**Module**: Scope

## Description

Reads the waveforms of the analog channels of a Rigol DHO1000 series oscilloscope over LAN or USB. Basic
functionality only: edge trigger, time base, channel scale and offset, averaging and the high resolution ADC modes.

## Usage

- Select at least one channel. Each selected channel returns one trace.
- The driver does not reset the instrument, so that settings made at the instrument are kept. "As is" leaves a
  setting unchanged.
- At the start of the run the screen is cleared and running acquisitions are stopped. Clearing the screen also
  clears the waveform in the memory, which the programming manual does not mention: without it, a run that times out
  without a trigger would return the waveform of the last successful run again.
- The waveforms are transferred in ASCII format, as shown on the screen (waveform mode NORM).

## Requirements

A Rigol DHO1000 series oscilloscope connected over LAN (TCPIP) or USB (USBTMC, VISA required).

## Parameters

- **Trigger source, coupling, slope and level** — the edge trigger. The level is sent in V.
- **Trigger delay** — a wait in s before the acquisition is started, e.g. to let other instruments settle.
- **Trigger timeout** — the time in s the driver waits for a trigger. The trigger status is polled once per second.
  After the timeout the acquisition is stopped and the waveform in the memory is read.
- **Time range** — "Time range in s" sets the time scale to a tenth of the value (10 divisions), "Time scale in
  s/div" sets the scale directly.
- **Time offset** — the offset of the main time base in s; an empty field leaves it unchanged.
- **ADC resolution** — 12 bit, or the bandwidth limited high resolution acquisition with 14 or 16 bit.
- **Acquisition** — "Continuous" starts continuous acquisitions with the trigger sweep NORMAL (only triggered events),
  "Single" one acquisition, "As is" starts none.
- **Average** — the number of averaged acquisitions. Averaging is only possible with the 12 bit ADC resolution and
  the acquisition "Continuous".
- **Channel range** — the full vertical range in V; the channel scale is set to an eighth of it (8 divisions).
- **Channel offset** — the vertical offset in V; an empty field or "As is" leaves it unchanged.

The memory depth is set to AUTO, and with it the sampling rate: the DHO sets the sampling rate from the memory depth
and the time scale, so it cannot be chosen.

## Outputs

- **Time** in s
- one trace per selected channel in V, named `CH<i> <channel name>`

## Limitations

- The DHO cannot report how many averages were acquired, and during continuous triggering it reports the status TD
  also when it already waits for the next trigger. With averaging, the acquisition therefore runs until the trigger
  timeout; set the timeout long enough for the number of averages. Without averaging, a trigger ends the wait.
- The status TD is reported only shortly after a trigger. Rare events can be missed and then end with the timeout.
- The time axis is calculated from the preamble so that it ends one time increment after the last point; the step
  is therefore slightly larger than the time increment of the instrument.

## Commands

In Instrument Control the driver offers `get_identification`, `clear_display`, `run_continuous`, `run_single`,
`stop_acquisition`, `set_waveform_format`, `set_waveform_mode`, `set_acquisition_type`, `set_average_count`,
`set_adc_resolution`, `set_memory_depth_auto`, `set_trigger_coupling`, `set_trigger_source`, `set_trigger_level`,
`set_trigger_slope`, `set_trigger_sweep`, `get_trigger_status`, `set_time_scale`, `set_time_offset`,
`set_channel_display`, `set_channel_scale`, `set_channel_offset`, `get_waveform_preamble`, `set_waveform_channel`
and `fetch_waveform`.
