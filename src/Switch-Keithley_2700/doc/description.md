# Switch Keithley 2700

This driver closes channels of the scanner cards of the Keithley 2700 and 2701 multimeter/data acquisition systems.
The sweep value is the channel to close. Use the driver Logger-Keithley_2700 to measure on the channels.

---

### Requirements:

- The instrument is connected via **RS-232**, **GPIB** or, for the 2701, **Ethernet**. RS-232 uses 9600 baud (the
  factory default) and CR as line termination.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At the start of the run the instrument is reset (`*RST`, `*CLS`), the beeper is switched off and all channels are
  opened. At the end the beeper is switched on again.
- For each sweep value the driver sends `ROUT:CLOS (@<value>)` and waits the switch settling time. A channel list
  such as `101:105` is passed on as it is.

---

### Parameters:

- **SweepMode**: `Channels`.
- **Switch settling time in ms**: wait time after closing a channel.

---

### Measurement Output:

- **Channels** (#): the closed channel as integer.

---

### Communication commands:

`get_identification`, `reset`, `clear_status`, `set_beep`, `open_all_channels` and `close_channels(channel_list)`.
