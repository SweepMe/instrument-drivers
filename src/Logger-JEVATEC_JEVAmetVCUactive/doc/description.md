# Logger JEVATEC JEVAmet VCU active

This driver reads the pressure of one measurement channel of a JEVATEC JEVAmet® VCU active vacuum controller over
RS232 or RS485.

---

### Requirements:

- The controller is connected to a COM port. No further libraries are needed; communication is handled by the
  SweepMe! port manager at 38400 baud.
- Set the communication interface in the device menu under **System → COM Port** to RS232 or RS485, matching the
  setting in the driver GUI.
- Set the baud rate in the device menu under **System → Data Rate** to 38400. The device must be restarted after
  changing the baud rate.
- **RS232**: connect the device with a standard 9-pin straight-through serial cable.
- **RS485**: follow the custom RS485 pin assignment of section 5.3.7 of the manual. Set the RS485 address in the
  device system menu and enter the same address in the driver GUI.
- A supported vacuum sensor is connected to one of the measurement channels CH1, CH2 or CH3.

---

### Usage:

- At the start of the run, the driver sets the pressure unit selected in the GUI (parameter 5;4).
- In every measurement point, the driver reads the pressure of the selected channel (parameter 29 of the channel).
- If the controller answers with an error text instead of a pressure, the driver returns `nan` and prints the answer
  to the Debug widget (F2), once until the answer changes. A NACK of the controller stops the run.

---

### Parameters:

- **Channel**: the measurement channel 1, 2 or 3.
- **Unit**: the pressure unit mbar, Torr, Pa, Micron or psi. It is set on the controller and used as the unit of the
  returned pressure.
- **Communication**: RS232 or RS485, matching the setting on the device.
- **RS485 Address**: only shown for RS485. The address 1 to 126 as set on the device; default 1.

---

### Measurement Output:

- **Pressure**: the pressure of the selected channel, in the unit selected under **Unit**.

---

### Known limitations:

- The driver does not change the communication settings of the controller; interface, baud rate and RS485 address
  must be set on the device.
