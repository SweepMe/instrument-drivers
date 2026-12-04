# Monochromator (Bentham TMc300)

**Module**: Monochromator

## Description

Controls the Bentham TMc300 monochromator and tunable light source through the Bentham hardware library
(`benhw64.dll`, shipped in `libs`). It changes filters, lamp, gratings and mirrors with the wavelength and switches the
bias light. Related systems: TMc150, Quantum Design / LOT MSH-300, MSH-150, MSHD-300, MSHD-150. Thanks to Heliatek
GmbH for the initial version of this driver.

## Requirements

- The `.cfg` (system configuration) and `.atr` (attribute) files that Bentham ships with the monochromator. Copy both
  to the public SweepMe! folder `CustomFiles`, optionally into a subfolder such as `Bentham TMc300`.
- The configuration file must declare a monochromator (`TM300...`) and a filter wheel (`FW...`); the first of each is
  used.

## Usage

- Press "Find ports" and select the combination of `.cfg` and `.atr` file to use (`<cfg file> // <atr file>`).
- Wavelength 0 selects white light, wavelength -1 closes the shutter (no light).
- If the monochromator is not configured yet, the system model is built from the `.cfg` and `.atr` files and the
  monochromator is parked before the first wavelength is set. The setup in memory is saved to
  `debug_setup_atstart.atr` (and, after a filter change, `debug_setup_SetFwheelPos.atr`) next to the `.atr` file.

## Parameters

- **SweepMode** — `Wavelength in nm` sets each sweep value as wavelength; with `None` the monochromator goes to the
  fixed **Wavelength** at the start of the run.
- **Wavelength** — the fixed wavelength in nm for SweepMode `None`.
- **EndPosition** — optional wavelength in nm to go to after the run; empty or 0 leaves the monochromator where it is.
- **Filter** — `Auto` uses the filters of the `.atr` file; a number from 1 to 5 uses this filter at all wavelengths; a
  filter string such as `1 <- 400 nm -> 2 <- 700 nm -> 3 <- 750 nm -> 4 <- 800 nm -> 5` uses filter 2 between 400 nm
  and 700 nm, and so on. Filter positions not named in the string are not used; position 6 is normally the shutter.
- **Lamp** — `Xenon`, `Halogen`, or a switch string such as `Xenon <- 600 nm -> Halogen`: xenon lamp below, halogen lamp
  from the given wavelength on. At the switch wavelength the driver waits 5.5 s for the mirror to settle.
- **BiasLight** — `None` leaves the bias light as it is, `Off` switches both sources off, `Source 1`, `Source 2` or
  `Source 1+2` switch the named sources on and the others off. Use `None` if the system has no bias light.

Filter and lamp strings can be added permanently to the options of the Filter and Lamp fields: copy the file
`Monochromator-Bentham_TMc300.ini` that comes with the driver to the public folder `CustomFiles` and add lines under
`[Filter]` and `[Lamp]`. If the file defines no filter string, the Filter field offers an example string.

The filter and lamp switch wavelengths are only changed in the memory of the library; the `.atr` file is not changed.
After a grating change the driver waits 0.8 s, after a filter change 2 s plus 0.5 s per position moved (unless the
wheel moved one position forward), since the library does not wait for these.

## Returns

- **Wavelength** in nm — the wavelength the monochromator reports.
- **Energy** in eV — the photon energy of this wavelength (NaN at 0 nm or below).
- **Filter** — the filter wheel position.
- **Grating** — the grating in use.

## Commands

In Instrument Control the driver offers `get_wavelength`, `set_wavelength`, `goto_wavelength` (waits for lamp, grating
and filter changes), `get_grating_pos`, `get_fwheel_pos`, `set_fwheel_pos`, `set_filter_switch_wavelength`,
`set_fwheel_switch_wlns` (a filter string), `set_sam_switch_wavelength`, `set_bias_light`, `close_shutter`, `park`,
`build_system_model`, `load_setup`, `initialise_system` and `save_setup`. The commands need `connect` first, which
loads the library. The driver has no identification command.
