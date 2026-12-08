# Monochromator Newport Oriel Cornerstone 260

This driver controls a Newport Oriel Cornerstone 260 monochromator (74100 series, e.g. 74125) or a similar model with
the same command set: wavelength, grating, filter wheel, motorized slits, output port and shutter.

---

### Requirements:

- A Cornerstone 260 connected via **COM** (RS-232, 9600 baud) or **GPIB**.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- On COM ports the instrument echoes every command, and the driver reads the echo back. On GPIB there is no echo.

---

### Usage:

- At run start the status byte is read (an error code is written to the debug log) and the wavelength unit is set to
  nm.
- When the module is configured, the input slit, the output port, the output slit and the shutter are set and read
  back. The shutter opens; it closes again at the end.
- For every wavelength of the sweep the driver selects the filter and the grating for that wavelength, then moves to
  the wavelength. The wavelength is rounded to three digits after the decimal separator, as the instrument stops
  communicating with more digits.
- With a sweep mode other than `Wavelength [nm]` (e.g. `None`), the driver moves to the fixed **Wavelength** once when
  the module is configured.
- At the end of the run any wavelength motion is stopped.

**Wavelength-dependent filters and gratings.** The options `1` to `6` (filter) and `1` to `3` (grating) keep one
filter or grating for all wavelengths. To change them at defined wavelengths, copy the template file
`Monochromator-Newport_OrielCornerstone260.ini` of this driver to the `CustomFiles` folder of your public SweepMe!
folder (context menu of the version manager: "Copy configuration (.ini) file to 'CustomFiles'") and edit it. Every
option in the section `[Filter]` or `[Grating]` becomes an entry of the Filter or Grating field, in the format

```
slot <- wavelength nm -> slot <- wavelength nm -> slot
```

for example `Filter1 = 1 <- 500 nm -> 2 <- 1000 nm -> 3 <- 1500 nm -> 4`: filter 1 up to 500 nm, filter 2 above
500 nm up to 1000 nm, and so on. A wavelength equal to a boundary uses the slot below it.

---

### Parameters:

- **SweepMode**: `Wavelength [nm]`, the sweep value is the wavelength in nm.
- **Wavelength**: fixed wavelength in nm, used only when the sweep mode is not `Wavelength [nm]`.
- **Output**: `Axial` or `Lateral` output port. The driver sends OUTPORT 2 for Axial and OUTPORT 1 for Lateral, as
  found on the instrument, although the manual numbers them the other way round. The output slit is slit 2 for Axial
  and slit 3 for Lateral.
- **Filter**: filter slot 1 to 6, or a wavelength-dependent entry of the INI file.
- **Grating**: grating 1 to 3, or a wavelength-dependent entry of the INI file.
- **SlitInput**, **SlitOutput**: `As is` leaves the slit untouched (manual slits), or a width of 3000, 1500 or 6 µm
  for a motorized slit. A width read back more than 5 µm away from the requested one stops the run.

---

### Measurement Output:

- **Wavelength (set)** in nm: the wavelength sent to the instrument.
- **Wavelength (real)** in nm: the wavelength position the instrument reports.
- **Filter** (#): the filter slot the instrument reports.
- **Grating** (#): the grating the instrument reports.

---

### Known limitations:

- The manual gives 6 to 2000 µm as slit range and the instrument limits larger values to 2000 µm, so the option
  `3000 (max)` stops the run with a message on such models.
- The error code is written to the debug log only if the status byte reads `20`; the manual also names `32` as the
  error answer.
- If the filter or the grating does not reach the requested slot, the wavelength is still sent and the run stops
  afterwards, as in earlier versions.
- Wavelengths beyond the maximum of a grating are not checked by the driver; the instrument flags them in its status
  byte, which is read only at run start.
- The returned wavelengths are read only after a new sweep value; with a fixed wavelength, Wavelength (real), Filter and
  Grating are NaN until then.
- USB connections are not supported.
