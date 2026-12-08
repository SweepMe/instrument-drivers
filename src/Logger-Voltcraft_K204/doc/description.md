# Logger Voltcraft K204

This driver reads the four thermocouple inputs T1 to T4 of a Voltcraft K204 datalogger over its serial interface and
returns the temperatures of the selected inputs in °C, °F or K.

---

### Requirements:

- The instrument is connected via **COM** (its RS-232 interface, directly or through a USB-serial adapter).
- No further libraries are needed. Communication is handled by the SweepMe! port manager with 9600 baud, 8 data bits,
  no parity and 1 stop bit, as the instrument requires.

---

### Usage:

- Select the channels you need and give each one a variable name. All variable names must be different and not
  empty.
- At the start of the run the driver asks for the model number and leaves the AVG/MAX/MIN mode of the instrument, so
  that it reports the current readings.
- For each measurement point the driver requests one data frame with all four inputs and returns the temperatures of
  the selected channels.

---

### Parameters:

- **Channel1** to **Channel4**: check boxes for the inputs T1 to T4 whose temperature is returned.
- **Channel1 variable** to **Channel4 variable**: the name of the returned variable of each channel, by default
  `Temperature1` to `Temperature4`.
- **Unit**: `°C`, `°F` or `K`, the unit of all returned temperatures. It is independent of the unit the instrument
  displays.

---

### Measurement Output:

- One temperature per selected channel, in the order Channel1 to Channel4, named by its **ChannelN variable** field
  and in the selected **Unit**, rounded to 0.1.
- An input without a valid reading (no thermocouple connected, out of range) returns NaN.

---

### Known limitations:

- The instrument sends its readings in the unit it displays (C/F button). The driver converts a reading in °F to °C
  first and then to the selected unit, so readings taken in °F can differ from the display by the last digit.
- If the answer of the instrument is not a complete data frame, all channels of that point return NaN and a message
  is written to the debug log; the run continues.
- If fewer than 45 bytes arrive within the timeout of 1 s, the run stops with a timeout error.
