# Logger Keithley 2700

This driver measures with the Keithley 2700 and 2701 multimeter/data acquisition systems, either on the front or rear
inputs or, with **Scanning**, on every channel of a channel list of the scanner cards. Each measurement point triggers
one reading per channel and reads the buffer when it is full.

---

### Requirements:

- The instrument is connected via **RS-232**, **GPIB** or, for the 2701, **Ethernet** (raw socket). RS-232 uses
  9600 baud (the factory default) and CR as line termination.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At the start of the run the instrument is reset, the error queue and the buffer are cleared and the beeper is
  switched off. At the end the beeper is switched on again.
- Without **Scanning**, the driver returns the mean of the readings of the channel list.
- With **Scanning**, it returns one value per channel of the channel list.

---

### Parameters:

- **Mode**: measurement function, e.g. `Voltage DC`, `Resistance`, `FResistance` (four-wire), `Temperature`.
- **Digits**: 4 to 7 digits of resolution (not used for Temperature and Continuity).
- **Trigger**: trigger source, `Immediate`, `Timer`, `Manual`, `Internal` (bus) or `External`.
- **Integration speed**: `Fast` (0.1 NPLC), `Medium` (1 NPLC) or `Slow` (10 NPLC).
- **Range**: `Auto` or a fixed range in the unit of the function (not used for Temperature and Continuity).
- **Temperature unit**: unit shown for the Temperature mode with scanning. It is not sent to the instrument.
- **Scanning**: scan the channel list, one value per channel.
- **Channel list**: e.g. `101:120` or `101,105`; ranges and single channels can be mixed.

---

### Measurement Output:

- Without scanning: one variable named after the mode (e.g. **DC Voltage** in V, **Resistance** in Ohm).
- With scanning: **<Mode> Dev<nn>** per channel, e.g. **Voltage DC Dev01** for channel 101.

---

### Communication commands:

`get_identification`, `reset`, `clear_error_queue`, `clear_buffer`, `clear_status`, `set_beep`, `set_function`,
`configure_measurement`, `set_auto_range`, `set_range`, `set_digits`, `set_nplc`, `set_continuous_initiation`,
`set_trigger_source`, `set_trigger_count`, `set_trigger_delay`, `set_sample_count`, `set_scan_list`,
`set_scan_trigger_source`, `set_scan_list_selection`, `initiate`, `get_buffer_usage` and `fetch_readings`.

---

### Known limitations:

- Readings are not averaged per channel when scanning.
- In the Temperature mode without scanning the variable is named **K** with the unit K, as in earlier versions.
