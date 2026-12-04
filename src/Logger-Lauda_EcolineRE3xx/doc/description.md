# Logger Lauda Ecoline RE3xx

This driver sets pump power, cooling mode and bath temperature of a Lauda Ecoline Staredition RE 3xx thermostat and
reads the outflow temperature and the status.

---

### Requirements:

- A Lauda Ecoline Staredition RE 3xx with RS-232 interface, connected via **COM** (9600 baud).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- When the driver is configured, pump power (`OUT SP 01`), operating mode (`OUT SP 02`) and bath temperature
  (`OUT SP 00`) are sent. The confirmation of each is read but not evaluated.
- Each measurement point reads the outflow temperature (`IN PV 00`) and the status (`STAT`).

---

### Parameters:

- **Pump power**: 0 to 5, where 0 switches the pump off.
- **Operating mode**: cooling "Auto", "Off", "On 50%" or "On 100%". Keep "Auto" to reach the bath temperature.
- **Temperature**: the bath temperature in °C.
- **Temperature unit**: only °C.

---

### Measurement Output:

- **Outflow temperature** in °C (PV 00), as the thermostat answers it.
- **Diagnosis**: the status of the thermostat, as the thermostat answers it; see page 70 of the operating
  instructions.

---

### Known limitations:

- The temperature is not checked against the range of the thermostat; the thermostat decides what it accepts.
- Both outputs are returned as the text the thermostat answers, not as numbers.
- The confirmations of the set commands are not checked.
