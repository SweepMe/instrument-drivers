# Switch Thorlabs CLD101x

This driver controls the laser diode output of the Thorlabs CLD101x compact laser diode and temperature controllers.
It sets the laser diode current or the optical power as sweep value and measures the laser diode current and voltage,
the photodiode current, and the optical power at every measurement point.

---

### Requirements:

- The instrument must be connected via **USB** (USBTMC). The Thorlabs VISA driver or NI-VISA must be installed.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- The interlock circuit must be closed and the key lock must be unlocked. Otherwise the driver stops at run start.

---

### Supported instruments:

- CLD1010LP, CLD1011LP, CLD1015
- The driver checks that the identification string contains `CLD101` and stops with an error for any other device.

---

### Usage:

- Add one Switch module with this driver. To control the TEC of the same instrument, add a Temperature module with
  the `Temperature-Thorlabs_CLD101x` driver and select the same USB port.
- At run start, the driver clears the status registers and checks interlock and key lock.
- When entering the branch, the laser diode output is switched off, the **Current limit in A** and the source function
  are set, and the swept setpoint is set to 0. The photodiode bias and the modulation are set as selected. Afterwards,
  the error queue is read and any reported error stops the run. Then the laser diode output is switched on.
- For each measurement point, the sweep value is sent as current or power setpoint, and all four output values are
  measured with separate `MEAS` queries.
- When leaving the branch, the laser diode output is always switched off.

---

### Parameters:

- **SweepMode**: `Current in A` sets the laser diode current in constant current mode (`SOUR:FUNC CURR`).
  `Power in W` sets the optical power in constant power mode (`SOUR:FUNC POW`), in which the instrument regulates the
  laser diode current using the photodiode current. `None` keeps the source function and setpoint of the instrument.
- **Current limit in A**: Laser diode current limit, default `0.1`. The value is checked against the maximum limit
  reported by the instrument. In `Current in A` mode, a sweep value above this limit stops the run.
- **PD response in A/W**: Photodiode responsivity used to convert the photodiode current into optical power. Leave
  empty to keep the value stored in the instrument. Only shown if **SweepMode** is `Power in W`.
- **PD bias**: Switches the photodiode bias voltage on or off.
- **PD bias voltage in V**: Photodiode bias voltage. Only shown if **PD bias** is checked.
- **Modulation**: Enables or disables the modulation of the laser diode source (`SOUR:AM`). The state is set at
  every run start, so an unchecked box also disables a modulation that was enabled at the front panel.

---

### Measurement Output:

- **LD current**: Measured laser diode current in A.
- **LD voltage**: Measured laser diode voltage in V.
- **PD current**: Measured photodiode current in A.
- **Optical power**: Optical power in W, calculated by the instrument from the photodiode current and the photodiode
  response.

---

### Caution:

- The laser diode output is switched on when entering the branch. The swept setpoint starts at 0 A or 0 W, but with
  **SweepMode** set to `None`, the setpoint currently stored in the instrument is applied.

---

### Known limitations:

- The voltage compliance of the laser diode output is fixed by the hardware and cannot be set.
- The photodiode range, the photodiode current setpoint in power mode, the laser diode polarity, and the temperature
  protection mode are not set by the driver and are taken from the instrument as they are.
- The **Optical power** is only meaningful if the photodiode response is set correctly.

---

### Related Drivers:

- `Temperature-Thorlabs_CLD101x`: TEC temperature control of the same instrument.
