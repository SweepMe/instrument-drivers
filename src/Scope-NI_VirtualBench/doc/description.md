# Scope NI VirtualBench

This driver records the analog channels 1 and 2 of the mixed-signal oscilloscope of a National Instruments
VirtualBench. For each measurement point one single acquisition is started and the traces of the enabled channels are
read out.

---

### Requirements:

- The VirtualBench must be connected via **USB**.
- The NI VirtualBench driver software must be installed. It provides the library `nilcicapi.dll`, which the driver
  loads when the run starts. Without it, the run stops with a message naming the library.
- The Python wrapper `pyvirtualbench` (MIT license) is included in the driver folder.
- The **Port** is the device name `<model>-<serial number>`, e.g. `VB8012-30A1C2D`. Click **Find ports** to list the
  VirtualBench devices connected via USB.

---

### Usage:

- At the start of the run the oscilloscope is opened and reset to its default configuration.
- When the module is entered, the driver writes timing, channel and trigger settings. If the time range and the
  sampling rate need more samples than the memory holds (838860), the sampling rate is reduced and a message names the
  new value. Sampling rates below 15260 1/s are raised to 15260 1/s, also with a message.
- For each measurement point one acquisition is started. It is triggered by the configured edge, or automatically if
  no trigger event occurs. The driver waits until the acquisition is complete and reads the traces.
- At the end of the run the acquisition is stopped and the oscilloscope and the library are released.

---

### Parameters:

- **Sampling rate** (module field): in 1/s; empty means 1e5 1/s.
- **Voltage range** (module field): `Voltage range in V:` sends half of the selected channel range as the vertical
  range, `Voltage scale in V/div:` four times the selected value.
- **TriggerSource**: `Channel 1` or `Channel 2`.
- **TriggerSlope**: `Rising`, `Falling` or `Both`.
- **TriggerLevel**, **TriggerHysteresis**: in V.
- **TriggerDelay**: shown, but not sent to the instrument.
- **TimeRange**: `Time range in s` uses the value as acquisition time, `Time scale in s/div` multiplies it by 8
  divisions.
- **Channel1**, **Channel2**: enable the channel. At least one channel must be enabled.
- **Channel1_Name**, **Channel2_Name**: the name of the returned variable of the channel.
- **Channel1_Range**, **Channel2_Range**: 5 V to 10 mV, see **Voltage range** above.
- **Channel1_Offset**, **Channel2_Offset**: in V.
- **Channel1_Coupling**, **Channel2_Coupling**: `DC` or `AC`.
- **Channel1_Probe**, **Channel2_Probe**: probe attenuation `1x` or `10x`.

---

### Measurement Output:

- **Time** in s: the time axis of the acquisition, an array. It spans the acquisition time the oscilloscope reports
  after the acquisition, so it also follows a `set_timing` sent by a script.
- **<Channel1_Name>** in V: the trace of channel 1, an array, if **Channel1** is enabled.
- **<Channel2_Name>** in V: the trace of channel 2, an array, if **Channel2** is enabled.

The arrays are saved in a separate file per measurement point.

---

### Communication commands:

- `get_identification()`: the device name and the version of the VirtualBench library.
- `reset_instrument()`: resets the oscilloscope to its default configuration.
- `set_timing(sample_rate, acquisition_time, pretrigger_time, sampling_mode)`, `get_timing()`: sample rate in 1/s,
  acquisition and pretrigger time in s, sampling mode `Sample` or `Peak detect`.
- `set_analog_channel(channel, channel_enabled, vertical_range, vertical_offset, probe_attenuation, coupling)`: one
  analog channel; probe attenuation `1` or `10`, coupling `AC` or `DC`. The fetched traces are assigned to the channels
  as last enabled with this command. If a script disables a channel that is selected in the GUI, the run stops with
  an error when its trace is to be returned.
- `set_analog_edge_trigger(trigger_channel, trigger_slope, trigger_level, trigger_hysteresis)`: edge trigger on an
  analog channel, slope `Rising`, `Falling` or `Either`; trigger instance A.
- `start_acquisition()`, `stop_acquisition()`: start a single acquisition, stop it.
- `fetch_analog_traces()`: waits for the acquisition to complete and returns one trace in V per enabled channel.

---

### Known limitations:

- Only analog channels 1 and 2 are offered, also on models with four channels (VB-8034). The digital channels are not
  read.
- The trigger delay, the input impedance and the bandwidth limit are not set.
- The time axis starts at 0 s at the first sample; the pretrigger time is fixed at 1 ns.
- The driver controls only the oscilloscope of the VirtualBench. The function generator, the power supply and the
  multimeter have their own drivers (Signal-, SMU- and Logger-NI_VirtualBench).
