# Switch Acton FA-448

This driver moves the six position filter wheel Acton FA-448 with its filter controller to a filter position. The
position is either swept directly, or chosen from a wavelength or photon energy, for example to select an order
sorting filter for a monochromator scan.

---

### Requirements:

- The filter controller must be connected via **GPIB** (IEEE-488 option, factory address 10) or **COM** (RS-232).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- Commands are terminated with `\r` (CR) on GPIB. The timeout of the port is 10 s, as a filter change takes about
  2.5 s per adjacent position.

---

### Usage:

- **Sweep mode** `Position`: the sweep value is the filter position, a whole number from 1 to 6.
- **Sweep mode** `Wavelength in nm`: the filter is selected from the sweep value in nm according to the field
  **Filter position**. Sweep values below 10 are refused, as they are probably an energy or a position.
- **Sweep mode** `Energy in eV`: the sweep value in eV is converted into a wavelength in nm, and the filter is selected
  according to the field **Filter position**. Sweep values above 10 are refused, as they are probably a wavelength.
- **Sweep mode** `None`: nothing is swept. The button **Apply** of the Test section sets the position entered in the
  field **Value**. **Filter position** must then be a single position.
- The button **Apply** sets the position entered in the field **Value** also for the sweep modes `Position` and
  `Wavelength in nm`; with `Energy in eV`, the entered value is used as an energy.
- After each move the driver asks the controller for the filter position (`?Filter`), once more before the
  measurement and once to return it.

#### Filter ranges from a configuration file

To define your own filter and wavelength ranges, copy the template file `Switch-Acton_FA-448.ini` of this driver
folder to the folder `CustomFiles` of your public SweepMe! folder, e.g. through the context menu "Copy configuration
(.ini) file to 'CustomFiles'" of the version manager. Each option of the section `[Filter]` appears as a choice of the
field **Filter position**, in the format

`slot <- wavelength nm -> slot <- wavelength nm -> slot`

For example, `3 <- 680 nm -> 2 <- 1030 nm -> 4 <- 1870 nm -> 6` selects slot 3 up to 680 nm, slot 2 up to 1030 nm,
slot 4 up to 1870 nm and slot 6 above. A wavelength equal to a limit selects the slot below it.

---

### Parameters:

- **Sweep mode**: `Position`, `None`, `Wavelength in nm` or `Energy in eV`, see *Usage*.
- **Filter position**: `1` to `6`, or a filter range of the configuration file. Used by the sweep modes
  `Wavelength in nm` and `Energy in eV`.
- **Home position**: `None` to leave the filter wheel where it is, or a position from 1 to 6 to which the filter wheel
  returns at the end of the run and after pressing **Stop**. The controller first reinitializes with `FHOME`, which
  moves the wheel to position 1, then moves to the home position.
- **Value** (Test section): a single filter position for the button **Apply**. A longer text stops the run.

---

### Measurement Output:

- **Position** (`#`): the answer of the controller to `?Filter`, as text, which holds the current filter position.

---

### Known limitations:

- The controller answers `ok` after each move and after `FHOME`. The driver does not read these answers, so a later
  `?Filter` may return a pending `ok` instead of the position.
- On COM the commands are terminated with the port manager's default `\n`, while the manual asks for a carriage return.
  Set the terminator in the port manager if the controller does not respond on COM.
- The home sequence runs twice at the end of a run, when the module leaves the branch and when the run ends.
