# Sycon STM-100

Logger driver for the Sycon STM-100 thickness and rate monitor. It returns thickness, rate, tooling, density and
crystal life.

## Requirements

- Connection via COM with a null modem cable. Set the baud rate of the monitor to 9600 with the DIP switches on the
  back.
- More information is on the [device page](https://sweep-me.net/device/85/Sycon_STM-100/).

## Parameters

All parameters are applied once at the start of the run.

- **Channel**: the channel (film) 1 to 9 to select, or `As is`.
- **Reset thickness**, **Reset time**: reset thickness and timer to zero. Both are off by default, so that an ongoing
  deposition is not reset by accident.
- **Set Density**, **Density in g/cm^3**: set the density, 0.500 to 99.99 g/cm^3.
- **Set Tooling**, **Tooling in %**: set the tooling, 10.0 to 399 %.

If the monitor does not accept the density or the tooling, the run stops with an error.

## Measurement output

| Variable | Unit |
|---|---|
| Thickness | nm |
| Rate | A/s |
| Tooling | % |
| Density | g/cm^3 |
| XTAL life | % |

XTAL life is the remaining crystal life: 100 % is fresh, 0 % is dead. If the crystal failed, NaN is returned.
Tooling and density are read once at the start of the run.
