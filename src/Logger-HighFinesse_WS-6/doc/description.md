# Logger HighFinesse WS-6

This driver reads wavelength, frequency, and optical unit temperature from a HighFinesse WS-6 wavelength meter.

---

### Requirements:

- The HighFinesse wavelength meter software must be installed and running. The driver talks to the running
  server application, it does not access the device directly.
- The driver loads `wlmData.dll`, which the HighFinesse installer places into the Windows `System32` folder
  (and, on 64-bit Windows, the 32-bit version into `SysWOW64`).
- The bitness of SweepMe! and of the loaded DLL must match, and client and server DLL must have the same
  version stamp apart from the 32/64-bit indicator, e.g. `[7.32.2.23]` works together with `[7.64.2.23]`,
  but not with `[7.32.2.22]`.
- The instrument is not accessed through a communication port, so no port has to be selected.

**Finding the right DLL:** the bitness is the second field of the DLL version stamp, which is shown in the
Details tab of the file properties in the Windows Explorer: `7.64.…` is 64-bit, `7.32.…` is 32-bit. Do not
rely on the folder names of the HighFinesse installation — a folder can contain DLLs of both bitnesses.
Loading a DLL of the wrong bitness fails with Windows error 193, "%1 is not a valid Win32 application".

**Configuring the DLL path:** is described in the wiki https://wiki.sweep-me.net/wiki/Configuration_File

---

### Usage:

- Start the HighFinesse software before the run. The driver checks that a server application is running and
  raises an error otherwise.
- The measurement mode of the server application is started during initialization and stopped at the end of
  the run.
- If the wavelength meter cannot calculate a value, for example because there is no signal or the signal is
  out of range, the driver returns `nan` and prints the reason to the Debug widget (F2). `nan` values are not
  drawn in the plot, so a missing value does not pull the curve down to zero.

**External trigger:** with an external trigger, each measurement point waits for the wavelength meter's next
measurement after a TTL pulse at the LEMO input marked "I" at the rear of the instrument:

- Results from before the point are discarded at the start of each measurement point, so a pulse that another
  module of the same branch causes (e.g. a pulse generator or a laser driver) is still collected.
- The driver waits after all modules of the branch have measured, so the trigger source does not have to come
  before the wavelength meter in the sequencer.
- The frequency is calculated from the wavelength of the same shot, so wavelength and frequency always belong to
  the same trigger.
- If no triggered result arrives within the trigger timeout, the run stops with an error.
- The pulse mode of the HighFinesse software is set at the start of the branch and restored at its end.

External triggering is an upgrade option of the wavelength meter. Without it, the run stops with an error that
names the missing option. For the timing requirements of the two modes, see chapter 2.4 of the WS-6 manual.

---

### Parameters:

- **Trigger**:
  - `Free running` (default): the HighFinesse software measures continuously with the pulse mode set there, and
    each point reads the latest result. This is the behaviour of earlier versions of the driver.
  - `External TTL, mode 1`: the rising edge of the TTL pulse ends the integration and reads out the sensors
    (pulse mode "Pulsed (externally triggered 1)"). The integration time is the time between the triggers.
  - `External TTL, mode 2`: the TTL pulse opens an integration window of fixed length (pulse mode "Pulsed
    (externally triggered 2)"). Use it for low repetition rates or lasers that emit between the pulses.
- **Integration window in µs** (mode 2 only): length of the integration window. The manual gives
  about 1000 µs to 10000 µs; the wavelength meter refuses values outside its range with an error.
- **Trigger timeout in s** (external modes only): how long a measurement point waits for a triggered result.

The path to `wlmData.dll` belongs to the computer rather than to a measurement and is therefore taken from a
config file.

By default the driver loads `wlmData.dll` by its file name, so Windows resolves it from the system folders.
This is the recommended setup and needs no config file.

To use a specific DLL, get the config file that is shipped with this driver into the `CustomFiles` folder of
your public SweepMe! folder: Tools -> Modules & Devices -> right-click on the version number of this driver ->
copy configuration file to public folder. Then edit `Logger-HighFinesse_WS-6.ini` there and set:

```ini
[DLL]
path = C:\Program Files\HighFinesse\Wavelength Meter WS6 1234\Projects\64\wlmData.dll
```

The driver only reads the file from `CustomFiles`. The copy inside the driver folder is the template and has
no effect, so it is not overwritten when the driver is updated.

---

### Note on the DLL declarations:

The driver calls `wlmData.dll` directly through `ctypes` instead of shipping the HighFinesse Python header
files `wlmData.py` and `wlmConst.py`. The argument and return types are therefore declared in the driver
itself, in `define_dll_signatures()`. This is not optional: `ctypes` assumes a C `int` return value for every
function, so without an explicit `restype` of `c_double` the wavelength, frequency, and temperature functions
would return meaningless numbers. The constants of `wlmConst.py` that the driver needs are listed at the top
of `main.py` with a reference to the manual chapter they come from.

---

### Communication commands:

The driver declares its commands with `@command` (pysweepme 1.6.1.5, SweepMe! 1.6.1.9 or newer), so they are
offered in Instrument Control and to scripts with units and allowed values:

- `fetch_wavelength`, `fetch_frequency`, `fetch_temperature`: the last result, without waiting for a new one.
- `wait_for_wavelength(timeout)`: the next result, only while an external trigger is configured.
- `get_pulse_mode` / `set_pulse_mode`, `get_pulse_integration` / `set_pulse_integration`: the trigger settings.
- `start_measurement_mode`, `stop_measurement_mode`, `clear_events`, `get_version`, `get_server_count`.

---

### Measurement Output:

- **Wavelength**: Vacuum wavelength of the last measurement shot in nm.
- **Frequency**: Vacuum frequency of the last measurement shot in THz.
- **Temperature**: Temperature inside the optical unit in °C.

---

### Known limitations:

- Only the first signal is read. Wavelength meters with a multi-channel switch or the double pulse option
  would need the `GetWavelengthNum` and `GetFrequencyNum` functions instead.
- Only one wavelength meter server may run at a time. With several servers, `wlmData.dll` talks to the last
  accessed one, so the driver stops with an error instead of reading from the wrong instrument.
- Linewidth, pressure, and interferometer pattern data are not exposed.
- The pulse mode numbers of the external trigger follow the current standard version with external trigger option
  (2 = mode 1, 3 = mode 2). Older versions and IR3 devices number the modes differently (manual, `SetPulseMode`)
  and are not supported in the external trigger modes.
