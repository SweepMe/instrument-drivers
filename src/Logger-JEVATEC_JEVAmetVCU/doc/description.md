# Logger JEVATEC JEVAmet VCU

This driver reads the pressure of one measurement channel of a JEVATEC JEVAmet® VCU vacuum controller over RS232 or
RS485.

---

### Requirements:

- The controller is connected to a COM port. No further libraries are needed; communication is handled by the
  SweepMe! port manager at 38400 baud.
- Set the communication interface in the device menu under **Config → Gen → rS** to RS232 or RS485. Changes take
  effect after a device restart.
- Set the baud rate in the device menu under **Config → Gen → bAud** to 38.4 (38400).
- **RS232**: connect the device with a standard 9-pin straight-through serial cable.
- **RS485**: follow the custom RS485 pin assignment of section 5.3.7 of the manual. Older models might not be able to
  set or read the RS485 address from the device menu. Workaround: read or set the address via RS232 (`RSA[XX]`), or
  use FF as address, which communicates with all devices.
- A supported vacuum sensor is connected to one of the measurement channels CH1, CH2 or CH3.

---

### Usage:

- At the start of the run, the driver sets the pressure unit selected in the GUI with the `SGP` command. The same
  command also sets 3 decimals, low display brightness, 38400 baud and the communication interface selected in the
  GUI (manual section 8.3.14).
- In every measurement point, the driver reads the pressure of the selected channel (`RPV`).
- If the controller reports a status other than OK (underrange, overrange, sensor off, no sensor, ...), the driver
  returns `nan` and prints the status to the Debug widget (F2), once until the status changes.

---

### Parameters:

- **Channel**: the measurement channel 1, 2 or 3. The number of channels depends on the device type: types AM and BM
  have 3 channels, type C has 2, types A0 and B0 have 1.
- **Unit**: the pressure unit mbar, Pa or Torr. It is set on the controller and used as the unit of the returned
  pressure.
- **Communication**: RS232 or RS485, matching the setting on the device.
- **RS485 Address**: only shown for RS485. The address 1 to 126 as entered on the device, or FF to address all
  devices (default).

---

### Measurement Output:

- **Pressure**: the pressure of the selected channel, in the unit selected under **Unit**.

---

### Known limitations:

- The driver overwrites the decimals (3) and the display brightness (low) of the controller at the start of the run,
  as the `SGP` command sets them together with the unit.
- Without a connected sensor the controller answers with `Err S`, which the manual does not describe; the driver
  returns `nan` in that case.
