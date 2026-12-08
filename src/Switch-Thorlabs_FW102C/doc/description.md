# Thorlabs FW102C

Switch driver for the Thorlabs FW102C motorized filter wheel with 6 or 12 positions. A filter is selected by its
position or, from a filter configuration, by a wavelength or a photon energy.

## Requirements

- Connection via the COM port of the filter wheel (USB virtual COM port), 115200 baud.

## Parameters

- **SweepMode**:
  - `Position`: the sweep value is the filter position.
  - `None`: the position in **Filter position** is set at the start of the run. **Apply** in the Test section
    sets the position given as value.
  - `Wavelength in nm`: the filter is chosen from the filter configuration selected in **Filter position**.
  - `Energy in eV`: the energy is converted to a wavelength, then the filter is chosen like for a wavelength.
    **Apply** in the Test section does not work in this mode.
- **Filter position**: a position 1 to 12, or a filter configuration from the configuration file.
- **Home position**: position to move to at the end of the run, or `None` to stay.

## Filter configurations

Copy the template `Switch-Thorlabs_FW102C.ini` of this driver to the `CustomFiles` folder (version manager: right-click
the driver, "Copy configuration (.ini) file to 'CustomFiles'"). Each option of the section `[Filter]` defines a
filter-wavelength dependence in the format

`filter slot <- wavelength -> filter slot <- wavelength -> filter slot`

for example `Filter1 = 3 <- 680 nm -> 2 <- 1030 nm -> 4 <- 1870 nm -> 6`: slot 3 below 680 nm, slot 2 from 680 nm
to 1030 nm, and so on. The configurations appear in the field **Filter position**.

## Measurement output

| Variable | Unit |
|---|---|
| Position | # |

## Notes

- After setting a position, the driver queries the position; the filter wheel answers when the position is reached,
  and the answer is read in the reach step.
