# Scope (Keysight InfiniiVision X-Series)

**Module**: Scope

## Description

This driver reads the analog channels of Keysight InfiniiVision X-Series oscilloscopes. For every measurement
point, one single acquisition is started, the driver waits until it is complete, and the waveforms of all selected
channels are read out as binary data.

## Requirements

- The oscilloscope must be connected via **USB**, **TCPIP** (LAN), or **GPIB** (optional GPIB module).
- No further libraries are needed. Communication, including the binary waveform data (IEEE 488.2 block), is
  handled by the SweepMe! port manager. SweepMe! 1.6.1.9 or newer is needed.
- The driver was developed with an MSO-X 3024T running firmware `07.40.2021031200`.

## Supported instruments

- The InfiniiVision X-Series, which share one remote command set: 1000 X (`DSOX1000`, `EDUX1000`), 2000 X, 3000 X,
  3000T X, 4000 X, and 6000 X, as DSOX and MSOX models with 2 or 4 analog channels. Models sold under the Agilent
  brand are included.
- The driver reads the model from the identification at the start of the run. The last digit of the model number is
  the number of analog channels, e.g. `MSO-X 3024T` has 4 and `DSO-X 2002A` has 2. Only the 3000 X-Series and above
  have 50 Ohm inputs.
- The older InfiniiVision 5000, 6000, and 7000 Series without the X are not covered.
- The digital channels of the MSO models are not read.

## Usage

- Add one **Scope** module and select this driver. All channels of the oscilloscope are handled by one instance.
- The GUI always offers 4 channels, because the model is only known after connecting. If a channel, a trigger source,
  or the `50 Ohm` impedance is selected that the connected model does not have, the run stops at the start with a
  message that names the model.
- Every combo box has an `As is` option, and the level and offset fields accept `As is`. With `As is`, the driver
  sends no command for this setting, so the oscilloscope can be set up at the front panel and only read out.
- At the start of a branch, the driver stops the oscilloscope, clears the error queue, and applies the settings in the
  order channels, timebase, acquisition, trigger. Unused channels are switched off, so that the used channels get more
  acquisition memory. Afterwards the error queue is read. If the oscilloscope rejected or clipped a setting, the run is
  stopped with a message such as `The oscilloscope did not accept all settings: -222,"Data out of range"`.
- For every measurement point, `:SINGle` is sent and the Run bit of the operation status register is polled until the
  acquisition is complete. With averaging, one single acquisition includes as many triggers as set in **Average**.
- If no trigger arrives within **Timeout**, the acquisition is stopped and the run ends with an error.
- At the end of the run, the oscilloscope stays stopped and shows the last acquisition.

## Parameters

- **Sweep mode**: the setting that follows the sweep value.
  - `None`: no setting is changed per measurement point.
  - `Time range in s`: full horizontal range of 10 divisions, `:TIMebase:RANGe`.
  - `Time scale in s/div`: horizontal scale, `:TIMebase:SCALe`.
  - `Time offset in s`: time from the trigger event to the time reference point on the screen, `:TIMebase:POSition`.
  - `Trigger level in V`: level of the edge trigger of the current trigger source.
- **Trigger source**: `Channel 1` to `Channel 4`, `External`, `Line`, or `Software`. The driver always uses the edge
  trigger. `Software` leaves the trigger settings unchanged and forces a trigger with `:TRIGger:FORCe` while the
  acquisition is running, which is the right choice for a free running signal.
- **Slope**: `Rising`, `Falling`, `Either`, or `Alternating`. Not shown for `Software`.
- **Coupling**: trigger coupling `DC`, `AC`, or `LF reject`. Not shown for `Line` and `Software`.
- **Level**: trigger level in V, or `As is`. Not shown for `Line` and `Software`.
- **Timeout**: maximum time in s to wait for the acquisition to complete, including all triggers of an average.
  Default `10`.
- **Time range**: `Time range in s` sets the full horizontal range, `Time scale in s/div` the scale per division. The
  value and the time offset fields are only shown if this is not `As is`. The time offset is the time from the trigger
  event to the time reference point, which is the screen center unless it was changed at the front panel.
- **Acquisition**: acquisition type `Normal`, `Average`, `High resolution`, or `Peak detect`.
- **Average**: number of averages from `2` to `65536`. Only shown if **Acquisition** is `Average`.
- **Sampling rate**: the sampling rate itself cannot be set on these oscilloscopes, it follows from the timebase and
  the acquisition memory. Instead, the number of transferred points is selected.
  - `Maximum points`: the complete acquisition record, up to several million points per channel.
  - `Number of points`: the record is decimated to at most the selected number of points. The oscilloscope rounds
    down to a value it can deliver, e.g. `10000` can result in `8333` points.
- **Voltage range**: whether the channel **Range** is the full vertical range of 8 divisions in V
  (`:CHANnel<n>:RANGe`) or the scale in V/div (`:CHANnel<n>:SCALe`). The offered values change accordingly.
- **Channel 1** to **Channel 4**: enables the channel. Channel 1 is enabled by default. The following fields are only
  shown for enabled channels.
  - **Name**: used in the variable name.
  - **Range**: range or scale as selected in **Voltage range**, at the probe tip.
  - **Offset**: voltage in V at the center of the screen, or `As is`.
  - **Coupling**: input coupling `DC` or `AC`.
  - **Impedance**: input impedance `1 MOhm` or `50 Ohm`. On the 1000 X and 2000 X-Series, which only have 1 MOhm
    inputs, no impedance command is sent.
  - **Probe**: probe attenuation `1:1`, `10:1`, or `100:1`. `As is` keeps the attenuation that is set or detected
    by the oscilloscope.

  Probe and impedance are set before range and offset, because the allowed ranges depend on them.

## Outputs

- **Time**: time axis in s, array. `0` is the trigger event.
- **CH<n> <Name>**: voltage in V of every enabled channel, array, in the order of the channel numbers.

All values are arrays that SweepMe! writes to a separate file per measurement point.

## Peak detect

In `Peak detect` mode, the oscilloscope transfers a minimum and a maximum value for every time interval, so the
waveform contains twice as many values as the preamble reports points. Both values of a pair get the time of their
interval, so the time axis contains every time twice. Plotted as a line, this gives the same envelope as on the
oscilloscope screen.

## Limitations

- **Only the edge trigger is supported.** Other trigger types and their settings have to be selected at the front
  panel and used with **Trigger source** `As is`.
- **A single acquisition does not auto-trigger.** With `:SINGle`, the oscilloscope waits for a trigger even if the
  trigger mode is set to Auto at the front panel. Use `Software` to read a signal without a trigger event.
- **With `Software`, the oscilloscope can show the message "Selection not possible in this mode".** A forced trigger
  that arrives just after the acquisition has finished is rejected by the oscilloscope. The acquired data is not
  affected, and the resulting entry in the error queue is cleared at the start of the next branch.
- **Averaging returns a reduced record.** With `Average`, the oscilloscope only provides the averaged measurement
  record, which has far fewer points than the acquisition memory, independent of **Sampling rate**.
- **Clipped values are not marked.** Signal parts outside the digitizer range are returned as the limit value of the
  digitizer.
- **Digital channels, math functions, segmented memory, and serial decoding are not read.**
- **The oscilloscope stays stopped after the run.** Press **Run/Stop** to continue the live display.

## Commands

In Instrument Control the driver offers `get_identification`, `clear_status`, `get_errors`, `single`,
`stop_acquisition`, `force_trigger`, `is_acquisition_running`, `set_waveform_format`, `set_waveform_byte_order`,
`set_waveform_unsigned`, `set_waveform_points_mode`, `set_waveform_points`, `set_waveform_source`,
`get_waveform_preamble`, `get_waveform_data`, `set_acquisition_type`, `set_average_count`, `set_time_range`,
`set_time_scale`, `set_time_position`, `set_trigger_mode_edge`, `set_trigger_source`, `set_trigger_slope`,
`set_trigger_coupling`, `set_trigger_level`, `set_channel_display`, `set_channel_range`, `set_channel_scale`,
`set_channel_offset`, `set_channel_coupling`, `set_channel_impedance` and `set_channel_probe`.

`get_waveform_data` returns the raw 16-bit values of the source selected with `set_waveform_source`, in the format the
driver sets at the start of a branch (`WORD`, `LSBFirst`, signed). Scale them with `get_waveform_preamble`:
voltage = (value - y_reference) * y_increment + y_origin.
