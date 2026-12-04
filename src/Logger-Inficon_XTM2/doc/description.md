# Inficon XTM/2

Reads thickness, deposition rate, tooling, density and crystal life of the active film of an Inficon XTM/2
deposition monitor.

## Requirements

- Connection via RS-232 (COM) at 9600 baud.
- Setup of the monitor: start the XTM/2 with the key 0 pressed, then set type = 1 and baud = 3; the IEEE setting does
  not matter.

## Parameters

- **Reset thickness**: reset the thickness at the start of the run. Without the reset, a running deposition can be
  observed without changing its values.
- **Channel**: the film to make active, 1 to 9, or `As is` to keep the active film.
- **Set density**, **Density in g/cm³**: set the density of the active film at the start of the run.
- **Set tooling**, **Tooling in %**: set the tooling of the active film at the start of the run.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Thickness | nm | thickness |
| Rate | A/s | deposition rate in Å/s |
| Tooling | % | tooling of the active film |
| Density | g/cm^3 | density of the active film |
| Xtal life | % | crystal life, 100 % = fresh, 0 % = dead, as in the other QCM drivers |

## Notes

- The active film is read once at the start of the run; do not change it during the run.
