# Switch Biophysical Tools P2CS

This driver sets the pressure of one channel of a Biophysical Tools P2CS pressure controller for microfluidics and
measures the pressure of that channel.

---

### Requirements:

- The P2CS must be connected via **USB**, where it appears as a virtual COM port. On Windows 10 and newer it is
  detected automatically.
- No further libraries are needed. Communication is handled by the SweepMe! port manager with 115200 baud and `\r\n`
  as end-of-line character.

---

### Usage:

- **Sweep mode** `Pressure in mbar`: the sweep value is the pressure in mbar of the selected channel. The other
  channels keep their pressures.
- **Sweep mode** `External` or `None`: the driver does not set a pressure and only measures the pressure of the
  selected channel, e.g. while the pressure is controlled through the analog input.
- At the start of the module, the pressure limits are sent to the controller.
- At the end of the run the pressure of all channels is set to 0 mbar.

---

### Parameters:

- **Sweep mode**: `Pressure in mbar`, `External` or `None`, see *Usage*.
- **Channel**: the pressure channel 1 to 4.
- **Pressure limit low in mbar**: the lowest pressure the controller may output. The driver accepts only -500 mbar or
  lower.
- **Pressure limit high in mbar**: the highest pressure the controller may output. It must be above 0 mbar.

---

### Measurement Output:

- **Pressure** (mbar): the measured pressure of the selected channel.
- **Pressure, set** (mbar): the pressure set, only with the sweep mode `Pressure in mbar`.

---

### Known limitations:

- The low pressure limit cannot be set above -500 mbar, so a stricter negative limit is not possible with this driver.
- The pressure limits are sent as a single value (`set:pressure:limit:lo -500.0`), while the manual describes one
  value per channel.
- The driver does not switch between USB and analog mode, or between the standard and high resolution pressure range.
