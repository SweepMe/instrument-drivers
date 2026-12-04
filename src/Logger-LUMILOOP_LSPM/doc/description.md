# Logger LUMILOOP LSPM

This driver reads the RF power of the channels of a LUMILOOP LSPM power meter. It communicates with the LUMILOOP TCP
server, which must be running while SweepMe! measures. The driver was created with the TCP server version 20240718.
For an LSProbe, please contact us and we can create a driver for it.

---

### Requirements:

- Install the LUMILOOP software. All downloads are at
  [https://lumiloop.de/support/documents-and-downloads/](https://lumiloop.de/support/documents-and-downloads/).
- Copy the calibration files of your power meter into the cal folder of the LUMILOOP software, for example
  `C:\Program Files (x86)\LUMILOOP\cal\lspm`. The calibration files must match the LSPM version and serial number:
  for version 2.0 and serial number 11 the folder is named `2v0sn11`.
- Start the LUMILOOP TCP server. It shows whether calibration files have been found.
- The LUMILOOP GUI application can check the connection to the device and can create a virtual device. A virtual
  device must be registered with a serial number for which calibration files are available.
- A VISA runtime is needed, as the driver connects through a VISA raw socket resource (port type TCPIP). Register
  the resource, for example with NI MAX of the NI VISA runtime, or with the tool of your VISA runtime:
  `TCPIP0::127.0.0.1::10001::SOCKET`. Port 10001 is the usual port for LSPM devices, and 127.0.0.1 is the address
  to use if SweepMe! and the TCP server run on the same computer.
- Communication is handled by the SweepMe! port manager; no further libraries are needed.

---

### Usage:

- Select the registered resource as **Port** and enter the serial number of your power meter.
- At the start of the run, the driver selects the power meter by its serial number. If the system is not ready yet,
  e.g. because the temperature has not settled, a message appears and the run waits until the system is ready; the
  run can be stopped while it waits.
- When the module is configured, the driver sets the mode, the compensation frequency and, in mode 1, the crossover
  frequency, and switches on the automatic video bandwidth. Each set value is read back and compared.
- At each measurement point, the power of all channels is read and the selected ones are returned.
- The compensation frequency can be changed during the run with the parameter syntax `{...}`, e.g. to hand over the
  sweep value of a signal generator. The driver then sets the new frequency before the next point.

---

### Parameters:

- **Serial number**: serial number of the LSPM, as registered with the TCP server. It is also used as the index of
  the power meter in all commands.
- **Channel 1**, **Channel 2**, **Channel 3**: the channels whose power is returned. A channel the power meter does
  not have stops the run with an error.
- **Compensation frequency in Hz**: frequency of the measured signal, at which the frequency dependent calibration
  correction is applied. It must lie within the calibration range of the power meter.
- **Mode**: operation mode `0` to `3`, described in the LSPM user manual. Mode `1` switches automatically between the
  two detectors at the crossover frequency, recommended when spanning a large frequency range.
- **Crossover frequency in Hz (Mode 1)**: frequency at which mode 1 switches the detectors. If the meter is not ready
  with the new crossover frequency, the previous one is restored and the run stops.

---

### Measurement Output:

| Variable | Unit | Description |
|---|---|---|
| Power 1 | dBm | power of channel 1, if selected |
| Power 2 | dBm | power of channel 2, if selected |
| Power 3 | dBm | power of channel 3, if selected |

---

### Known limitations:

- LSPM 1.0 and LSPM 2.0 devices work with this driver, but a device of each version can have the same serial number.
  The driver cannot distinguish them yet. Please contact us if you have this case.
- Triggering, sweep times and a manual video bandwidth are not offered in the GUI.
- `reset()` sends `*RST`, which the TCP server does not support yet.
- After a change of the compensation frequency during the run, the driver does not check it against the calibration
  range; a frequency the power meter does not accept stops the run when it is read back.
