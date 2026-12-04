# Monochromator (Quantum Design MSH-300)

**Module**: Monochromator

## Description

Controls the Quantum Design (former LOT) monochromators MSH-300, MSH-150, MSH-300F and MSH-150F through the LotHW
library that comes with this driver. Keywords: LOT. We like to thank TU Dresden (Toni B&auml;rschneider and Jakob
Wolansky) for providing the initial version of this driver.

![Quantum Design MSH-300 monochromator](https://wiki.sweep-me.net/images/9/97/Monochromator-MSH-300.png)

## Requirements

- Copy the .xml configuration file that came with the monochromator to the public SweepMe! folder `CalibrationFiles`.
  Subfolders can be used to organize several configuration files. The file name must contain `SN` to be found.

## Usage

- Use the 'Find Ports' button to list all .xml configuration files and select the one of your monochromator. With
  several monochromators, the serial number in the file name tells them apart.
- To sweep wavelengths, select the Sweep mode `Wavelength in nm`. Sweep values below 10 are refused as they are
  probably energies.
- With the Sweep mode `Energy in eV` the sweep value is converted to a wavelength; a value above 100 is taken as a
  wavelength in nm.
- If the Sweep mode is `None`, the wavelength in the section Parameters is used.
- The library is loaded and the monochromator initialised in the first run only; later runs reuse the connection and
  initialise again only if the monochromator cannot move to the start wavelength.

## Parameters

- **Filter** - `Auto` selects the filter from the wavelength as given in the .xml configuration file. A number uses
  only that filter wheel position. More options, e.g. `1 <- 400 nm -> 2 <- 600 nm -> 3`, can be added in the section
  `Filter` of the driver's config file in `CustomFiles`; they set the wavelength from which on each filter is used.
- **Grating** - `Auto`, a grating number 1 to 3, or switch wavelengths such as `1 <- 500 nm -> 3 <- 1000 nm -> 2`
  (section `Grating` of the config file), as for the filter.
- **Input**, **Output** - `Axial` or `Lateral` port, if the monochromator has switchable mirrors (sam1, sam2).
- **EndPosition** - a wavelength in nm to move to at the end of the run; empty to stay.

Switch wavelengths set by the driver are not written to the .xml configuration file. At the end of the run the shutter
is closed: the filter wheel moves to its last position, which is reserved for the shutter.

## Outputs

- **Wavelength** in nm, **Energy** in eV, **Filter** (filter wheel position) and **Grating** (grating number).

## Limitations

- A custom change of grating and filter during the sweep is not possible, yet.

## Commands

In Instrument Control the driver offers `get_identification` (version of the LotHW library), `build_system_model`,
`initialise_monochromator`, `set_input_port`, `get_input_port`, `set_output_port`, `get_output_port`,
`set_wavelength`, `get_wavelength`, `get_grating`, `close_shutter`, `set_filter`, `get_filter`, `get_number_turrets`,
`get_number_gratings`, `get_number_filters`, `set_auto_grating`, `set_filterwheel_switch_wavelength`,
`set_grating_switch_wavelength`, `set_sam1_switch_wavelengths` and `set_sam2_switch_wavelengths`.
