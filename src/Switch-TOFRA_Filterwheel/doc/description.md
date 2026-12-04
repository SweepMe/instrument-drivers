# TOFRA Filterwheel

Driver for the TOFRA filter wheels of the 107 and 109 series with 12 filter positions, used with the Switch module.

## Requirements

- Connection via a COM port, 9600 baud, `CR LF` as termination.

## Parameters

- **SweepMode**:
  - `Filter` moves to the filter of the sweep value, 1 to 12.
  - `Wavelength in nm` and `Energy in eV` choose the filter with the wavelength map selected in **Filter position**.
  - `None` moves to the filter given in the field 'Value' when the button 'Apply' is pressed. It is a convenience
    setting when no sweep is made, equivalent to a sweep with one value.
- **Filter position**: a filter 1 to 12, or a wavelength map like `3 <- 400 nm -> 2 <- 600 nm -> 4 <- 900 nm -> 6`:
  filter 3 below 400 nm, filter 2 from 400 nm to 600 nm, and so on. Define your own maps in the file
  `Switch-TOFRA_Filterwheel.ini` in the section `[Filter]`. With **SweepMode** `None`, use a single filter.
- **End position**: filter to move to at the end of the run; `None` stays.

## Behaviour

- At the start of the run, the motor is set up (microsteps, currents, velocity, acceleration) and moves to the home
  position, which is filter 1.
- A move is retried up to three times if the position is not reached within 3 s.
- In the mode `Energy in eV`, the energy is converted to a wavelength in nm first.

## Measurement Output

| Variable | Unit |
|---|---|
| Filter | |

The filter that was set.

## Commands

The driver offers the commands `move_to_filter`, `go_home`, `set_position`, `get_position` (motor position in steps)
and `get_identification`, e.g. for a CustomFunction script or pysweepme.
