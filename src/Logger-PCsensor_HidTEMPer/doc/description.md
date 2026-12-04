# Logger PCsensor HidTEMPer

This driver reads the temperature of a PCsensor HidTEMPer USB thermometer.

---

### Requirements:

- A PCsensor HidTEMPer thermometer connected via USB.
- The vendor library `HidFTDll.dll`, which comes with the free software of PCsensor:
  http://pcsensor.com/software-d6.html
- Put `HidFTDll.dll` into the folder 'External libraries' of the public SweepMe! folder. The driver loads it only from
  there (the `readme.txt` of the driver folder names the driver folder; that is outdated). SweepMe! 1.6.1 and newer run
  64-bit Python and need a 64-bit `HidFTDll.dll`.

---

### Usage:

- Use "Find ports" to list the connected devices. A port is the index of a device: 0, 1, ...
- The temperature is read at every measurement point.

---

### Parameters:

- None besides the port.

---

### Measurement Output:

- **Temperature** in °C.

---

### Known limitations:

- The humidity of models with a humidity sensor is not read.
- If the DLL answers 888 or 999 instead of a temperature, the connection is regarded as lost and the run stops.

---

### Communication commands:

- `detect_devices()`: detect the devices and return their number; needed before any other command.
- `set_current_device(device_index)`: select the device the following commands address.
- `initialize_configuration()`: initialize the selected device.
- `get_temperature()`: the temperature of the selected device in °C.
- `close_device()`: close the selected device.
